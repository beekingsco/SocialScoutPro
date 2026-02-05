#!/usr/bin/env python3
"""
Social Scout Pro - Video Processor Service
Processes uploaded videos into social media clips
"""

import os
import sys
import json
import time
import signal
import logging
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
from concurrent.futures import ThreadPoolExecutor
import threading

# Add parent directory for shared modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from processor.config import ProcessorConfig, load_config
from processor.video_analyzer import VideoAnalyzer
from processor.clip_generator import ClipGenerator
from processor.caption_renderer import CaptionRenderer
from processor.webhooks import WebhookClient
from processor.llm_client import LLMClient

# Import shared job queue
from shared.job_queue import JobQueue, Job as QueueJob, JobStatus as QueueJobStatus

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/video-processor.log')
    ]
)
logger = logging.getLogger('video-processor')


class VideoProcessorService:
    """Main video processor service"""

    def __init__(self, config: ProcessorConfig):
        self.config = config
        self.running = False
        self.active_jobs: Dict[str, QueueJob] = {}

        # Initialize shared job queue
        self.job_queue = JobQueue()

        # Initialize components
        self.analyzer = VideoAnalyzer(config)
        self.clip_generator = ClipGenerator(config)
        self.caption_renderer = CaptionRenderer(config)
        self.webhook_client = WebhookClient(config)

        # Initialize LLM client for clip suggestions
        self.llm_client = LLMClient(
            base_url=f"http://localhost:{config.llm_service_port if hasattr(config, 'llm_service_port') else 8081}"
        )

        # Thread pool for concurrent processing (limited by config)
        self.executor = ThreadPoolExecutor(
            max_workers=config.max_concurrent_jobs,
            thread_name_prefix='video-worker'
        )

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        logger.info(f"Video Processor initialized - Profile: {config.profile}")
        logger.info(f"Max concurrent jobs: {config.max_concurrent_jobs}")
        logger.info(f"Max resolution: {config.max_resolution}p")

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info("Shutdown signal received, stopping...")
        self.stop()

    def start(self):
        """Start the video processor service"""
        self.running = True
        logger.info("Video Processor Service starting...")

        # Ensure directories exist
        self._ensure_directories()

        # Start job queue processor
        self._process_queue()

    def stop(self):
        """Stop the service gracefully"""
        self.running = False
        self.executor.shutdown(wait=True)
        logger.info("Video Processor Service stopped")

    def _ensure_directories(self):
        """Create required directories"""
        dirs = [
            self.config.uploads_dir,
            self.config.processing_dir,
            self.config.output_dir,
            Path('logs')
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def queue_video(self, video_path: str, user_id: str = None,
                    brand_id: str = None, options: Dict = None) -> QueueJob:
        """Queue a video for processing"""
        import hashlib
        timestamp = datetime.now().isoformat()
        hash_input = f"{video_path}:{timestamp}"
        job_id = hashlib.sha256(hash_input.encode()).hexdigest()[:12]

        job = QueueJob(
            id=job_id,
            video_path=video_path,
            user_id=user_id,
            brand_id=brand_id,
            options=options or {}
        )

        self.job_queue.enqueue(job)
        logger.info(f"Queued job {job.id} for {video_path}")

        # Notify OpenClaw
        self.webhook_client.send('video_processing_queued', {
            'job_id': job.id,
            'video_name': Path(video_path).name
        })

        return job

    def _process_queue(self):
        """Main loop to process job queue"""
        while self.running:
            try:
                # Check if we can start another job
                active_count = len([j for j in self.active_jobs.values()
                                   if j.status == QueueJobStatus.PROCESSING])

                if active_count >= self.config.max_concurrent_jobs:
                    time.sleep(0.5)
                    continue

                # Poll for next pending job from shared queue
                job = self.job_queue.dequeue()
                if job is None:
                    # No pending jobs, wait and retry
                    time.sleep(1.0)
                    continue

                # Process the job
                self.active_jobs[job.id] = job
                self.executor.submit(self._process_video, job)

            except Exception as e:
                logger.error(f"Queue processing error: {e}")

    def _process_video(self, job: QueueJob):
        """Process a single video job"""
        try:
            job.status = QueueJobStatus.PROCESSING
            logger.info(f"[{job.id}] Starting processing: {job.video_path}")

            # Notify start
            self.webhook_client.send('video_processing_started', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name
            })

            # Step 1: Analyze video (local analysis - scenes, metadata)
            logger.info(f"[{job.id}] Analyzing video...")
            analysis = self.analyzer.analyze(job.video_path)

            # Step 2: Get clip recommendations from LLM Service
            logger.info(f"[{job.id}] Getting clip recommendations from LLM service...")
            max_clips = job.options.get('max_clips', self.config.max_clips_per_video)

            llm_response = self.llm_client.analyze_video(
                transcript=analysis.full_transcript if hasattr(analysis, 'full_transcript') else "",
                scenes=[asdict(s) for s in analysis.scenes] if analysis.scenes else [],
                metadata={
                    'duration': analysis.metadata.duration if analysis.metadata else 0,
                    'resolution': f"{analysis.metadata.width}x{analysis.metadata.height}" if analysis.metadata else '1080p',
                    'fps': analysis.metadata.fps if analysis.metadata else 30,
                },
                brand_info={'brand_id': job.brand_id} if job.brand_id else None
            )

            # Convert LLM response to clip suggestions
            clip_suggestions = llm_response.get('clips', [])[:max_clips]

            # Step 3: Generate clips
            logger.info(f"[{job.id}] Generating {len(clip_suggestions)} clips...")
            output_clips = []

            for i, suggestion in enumerate(clip_suggestions):
                title = suggestion.get('title', f'Clip {i+1}')
                logger.info(f"[{job.id}] Creating clip {i+1}/{len(clip_suggestions)}: {title}")

                clip_path = self.clip_generator.create_clip(
                    job=job,
                    suggestion=suggestion,
                    clip_index=i
                )

                # Step 4: Add captions if enabled
                if job.options.get('add_captions', True):
                    logger.info(f"[{job.id}] Adding captions to clip {i+1}...")
                    clip_path = self.caption_renderer.render_captions(
                        clip_path=clip_path,
                        suggestion=suggestion,
                        brand_id=job.brand_id
                    )

                output_clips.append({
                    'path': str(clip_path),
                    'title': title,
                    'description': suggestion.get('description', ''),
                    'duration': suggestion.get('end_time', 0) - suggestion.get('start_time', 0),
                    'suggested_platforms': suggestion.get('platforms', ['tiktok', 'instagram'])
                })

            # Mark job as complete in shared queue
            self.job_queue.complete(job.id, result={
                'clips': output_clips,
                'output_paths': [c['path'] for c in output_clips]
            })

            logger.info(f"[{job.id}] Processing complete - {len(output_clips)} clips generated")

            # Notify completion
            self.webhook_client.send('video_processing_complete', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name,
                'clips_generated': len(output_clips),
                'output_paths': [c['path'] for c in output_clips]
            })

        except Exception as e:
            logger.error(f"[{job.id}] Processing failed: {e}", exc_info=True)

            # Mark job as failed in shared queue
            self.job_queue.fail(job.id, str(e))

            # Notify failure
            self.webhook_client.send('video_processing_failed', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name,
                'error_message': str(e)
            })

        finally:
            # Remove from active jobs
            self.active_jobs.pop(job.id, None)

    def get_job_status(self, job_id: str) -> Optional[QueueJob]:
        """Get status of a job"""
        return self.job_queue.get_job(job_id)


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════╗
    ║   Social Scout Pro - Video Processor        ║
    ╚═══════════════════════════════════════════════╝
    """)

    # Load configuration
    config = load_config()

    # Create and start service
    service = VideoProcessorService(config)

    try:
        service.start()
    except KeyboardInterrupt:
        pass
    finally:
        service.stop()


if __name__ == '__main__':
    main()

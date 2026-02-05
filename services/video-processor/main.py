#!/usr/bin/env python3
"""
Visit First Monday - Video Processor Service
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
import queue

# Add parent directory for shared modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from processor.config import ProcessorConfig, load_config
from processor.video_analyzer import VideoAnalyzer
from processor.clip_generator import ClipGenerator
from processor.caption_renderer import CaptionRenderer
from processor.job_manager import JobManager, Job, JobStatus
from processor.webhooks import WebhookClient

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
        self.job_queue: queue.Queue = queue.Queue()
        self.active_jobs: Dict[str, Job] = {}

        # Initialize components
        self.job_manager = JobManager(config)
        self.analyzer = VideoAnalyzer(config)
        self.clip_generator = ClipGenerator(config)
        self.caption_renderer = CaptionRenderer(config)
        self.webhook_client = WebhookClient(config)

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
                    brand_id: str = None, options: Dict = None) -> Job:
        """Queue a video for processing"""
        job = self.job_manager.create_job(
            video_path=video_path,
            user_id=user_id,
            brand_id=brand_id,
            options=options or {}
        )

        self.job_queue.put(job)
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
                # Check for new jobs (with timeout to allow shutdown)
                try:
                    job = self.job_queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                # Check if we can start another job
                active_count = len([j for j in self.active_jobs.values()
                                   if j.status == JobStatus.PROCESSING])

                if active_count >= self.config.max_concurrent_jobs:
                    # Re-queue and wait
                    self.job_queue.put(job)
                    time.sleep(0.5)
                    continue

                # Process the job
                self.active_jobs[job.id] = job
                self.executor.submit(self._process_video, job)

            except Exception as e:
                logger.error(f"Queue processing error: {e}")

    def _process_video(self, job: Job):
        """Process a single video job"""
        try:
            job.status = JobStatus.PROCESSING
            job.started_at = datetime.now()
            self.job_manager.update_job(job)

            logger.info(f"[{job.id}] Starting processing: {job.video_path}")

            # Notify start
            self.webhook_client.send('video_processing_started', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name
            })

            # Step 1: Analyze video
            logger.info(f"[{job.id}] Analyzing video...")
            analysis = self.analyzer.analyze(job.video_path)
            job.metadata['analysis'] = asdict(analysis)

            # Step 2: Get clip recommendations from LLM
            logger.info(f"[{job.id}] Getting clip recommendations...")
            clip_suggestions = self.analyzer.get_clip_suggestions(
                analysis=analysis,
                brand_id=job.brand_id,
                max_clips=job.options.get('max_clips', self.config.max_clips_per_video)
            )

            # Step 3: Generate clips
            logger.info(f"[{job.id}] Generating {len(clip_suggestions)} clips...")
            output_clips = []

            for i, suggestion in enumerate(clip_suggestions):
                logger.info(f"[{job.id}] Creating clip {i+1}/{len(clip_suggestions)}: {suggestion.title}")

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
                    'title': suggestion.title,
                    'description': suggestion.description,
                    'duration': suggestion.end_time - suggestion.start_time,
                    'suggested_platforms': suggestion.platforms
                })

            # Complete the job
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            job.output_paths = [c['path'] for c in output_clips]
            job.metadata['clips'] = output_clips
            self.job_manager.update_job(job)

            logger.info(f"[{job.id}] Processing complete - {len(output_clips)} clips generated")

            # Notify completion
            self.webhook_client.send('video_processing_complete', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name,
                'clips_generated': len(output_clips),
                'output_paths': job.output_paths
            })

        except Exception as e:
            logger.error(f"[{job.id}] Processing failed: {e}", exc_info=True)
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = datetime.now()
            self.job_manager.update_job(job)

            # Notify failure
            self.webhook_client.send('video_processing_failed', {
                'job_id': job.id,
                'video_name': Path(job.video_path).name,
                'error_message': str(e)
            })

        finally:
            # Remove from active jobs
            self.active_jobs.pop(job.id, None)

    def get_job_status(self, job_id: str) -> Optional[Job]:
        """Get status of a job"""
        return self.job_manager.get_job(job_id)


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════╗
    ║   Visit First Monday - Video Processor        ║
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

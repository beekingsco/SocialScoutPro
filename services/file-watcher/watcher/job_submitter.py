"""
Job Submitter - Submit jobs to the shared queue
"""

import sys
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

# Add shared module to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.job_queue import JobQueue, Job

logger = logging.getLogger('file-watcher.job-submitter')


class JobSubmitter:
    """Submit video processing jobs to the shared queue"""

    def __init__(self):
        self.queue = JobQueue()

    def submit(
        self,
        video_path: str,
        user_id: str = None,
        brand_id: str = None,
        options: Dict[str, Any] = None
    ) -> Job:
        """
        Submit a new video processing job.

        Args:
            video_path: Path to the video file
            user_id: Optional user ID
            brand_id: Optional brand ID
            options: Processing options

        Returns:
            The created Job
        """
        # Generate job ID
        timestamp = datetime.now().isoformat()
        hash_input = f"{video_path}:{timestamp}"
        job_id = hashlib.sha256(hash_input.encode()).hexdigest()[:12]

        job = Job(
            id=job_id,
            video_path=video_path,
            user_id=user_id,
            brand_id=brand_id,
            options=options or {}
        )

        self.queue.enqueue(job)

        logger.info(f"Submitted job {job_id} for {Path(video_path).name}")

        return job

    def get_status(self, job_id: str) -> Optional[Job]:
        """Get job status"""
        return self.queue.get_job(job_id)

    def get_pending_count(self) -> int:
        """Get number of pending jobs"""
        return self.queue.get_pending_count()

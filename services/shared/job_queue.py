"""
Job Queue - File-based job queue for service coordination
"""

import os
import json
import time
import fcntl
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum

logger = logging.getLogger('shared.job-queue')


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Job:
    """A processing job"""
    id: str
    video_path: str
    status: JobStatus = JobStatus.PENDING
    user_id: Optional[str] = None
    brand_id: Optional[str] = None
    options: Dict[str, Any] = None
    created_at: str = None
    started_at: str = None
    completed_at: str = None
    error: str = None
    result: Dict[str, Any] = None

    def __post_init__(self):
        if self.options is None:
            self.options = {}
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "video_path": self.video_path,
            "status": self.status.value if isinstance(self.status, JobStatus) else self.status,
            "user_id": self.user_id,
            "brand_id": self.brand_id,
            "options": self.options,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "result": self.result,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Job":
        status = data.get("status", "pending")
        if isinstance(status, str):
            status = JobStatus(status)

        return cls(
            id=data["id"],
            video_path=data["video_path"],
            status=status,
            user_id=data.get("user_id"),
            brand_id=data.get("brand_id"),
            options=data.get("options", {}),
            created_at=data.get("created_at"),
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            error=data.get("error"),
            result=data.get("result"),
        )


class JobQueue:
    """
    File-based job queue for coordinating services.
    Uses file locking for safe concurrent access.
    """

    def __init__(self, queue_dir: Path = None):
        if queue_dir is None:
            # Default to project root/data/jobs/
            project_root = Path(__file__).parent.parent.parent
            queue_dir = project_root / "data" / "jobs"

        self.queue_dir = Path(queue_dir)
        self.queue_file = self.queue_dir / "queue.json"
        self.lock_file = self.queue_dir / ".queue.lock"

        # Ensure directory exists
        self.queue_dir.mkdir(parents=True, exist_ok=True)

        # Initialize queue file if needed
        if not self.queue_file.exists():
            self._write_queue({"jobs": []})

    def _acquire_lock(self):
        """Acquire file lock for safe concurrent access"""
        self._lock_fd = open(self.lock_file, "w")
        fcntl.flock(self._lock_fd.fileno(), fcntl.LOCK_EX)

    def _release_lock(self):
        """Release file lock"""
        if hasattr(self, "_lock_fd"):
            fcntl.flock(self._lock_fd.fileno(), fcntl.LOCK_UN)
            self._lock_fd.close()

    def _read_queue(self) -> Dict[str, Any]:
        """Read queue from file"""
        try:
            with open(self.queue_file, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {"jobs": []}

    def _write_queue(self, data: Dict[str, Any]):
        """Write queue to file"""
        with open(self.queue_file, "w") as f:
            json.dump(data, f, indent=2)

    def enqueue(self, job: Job) -> Job:
        """Add a job to the queue"""
        try:
            self._acquire_lock()

            queue_data = self._read_queue()
            queue_data["jobs"].append(job.to_dict())
            self._write_queue(queue_data)

            logger.info(f"Enqueued job {job.id}: {job.video_path}")
            return job

        finally:
            self._release_lock()

    def dequeue(self) -> Optional[Job]:
        """Get and claim the next pending job"""
        try:
            self._acquire_lock()

            queue_data = self._read_queue()

            # Find first pending job
            for i, job_data in enumerate(queue_data["jobs"]):
                if job_data["status"] == JobStatus.PENDING.value:
                    # Mark as processing
                    job_data["status"] = JobStatus.PROCESSING.value
                    job_data["started_at"] = datetime.now().isoformat()
                    queue_data["jobs"][i] = job_data
                    self._write_queue(queue_data)

                    job = Job.from_dict(job_data)
                    logger.info(f"Dequeued job {job.id}")
                    return job

            return None

        finally:
            self._release_lock()

    def complete(self, job_id: str, result: Dict[str, Any] = None):
        """Mark a job as completed"""
        try:
            self._acquire_lock()

            queue_data = self._read_queue()

            for i, job_data in enumerate(queue_data["jobs"]):
                if job_data["id"] == job_id:
                    job_data["status"] = JobStatus.COMPLETED.value
                    job_data["completed_at"] = datetime.now().isoformat()
                    job_data["result"] = result
                    queue_data["jobs"][i] = job_data
                    self._write_queue(queue_data)
                    logger.info(f"Completed job {job_id}")
                    return

        finally:
            self._release_lock()

    def fail(self, job_id: str, error: str):
        """Mark a job as failed"""
        try:
            self._acquire_lock()

            queue_data = self._read_queue()

            for i, job_data in enumerate(queue_data["jobs"]):
                if job_data["id"] == job_id:
                    job_data["status"] = JobStatus.FAILED.value
                    job_data["completed_at"] = datetime.now().isoformat()
                    job_data["error"] = error
                    queue_data["jobs"][i] = job_data
                    self._write_queue(queue_data)
                    logger.error(f"Failed job {job_id}: {error}")
                    return

        finally:
            self._release_lock()

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID"""
        queue_data = self._read_queue()

        for job_data in queue_data["jobs"]:
            if job_data["id"] == job_id:
                return Job.from_dict(job_data)

        return None

    def get_pending_count(self) -> int:
        """Get number of pending jobs"""
        queue_data = self._read_queue()
        return sum(1 for j in queue_data["jobs"] if j["status"] == JobStatus.PENDING.value)

    def get_all_jobs(self, status: JobStatus = None, limit: int = 50) -> List[Job]:
        """Get all jobs, optionally filtered by status"""
        queue_data = self._read_queue()

        jobs = [Job.from_dict(j) for j in queue_data["jobs"]]

        if status:
            jobs = [j for j in jobs if j.status == status]

        # Sort by created_at descending
        jobs.sort(key=lambda j: j.created_at or "", reverse=True)

        return jobs[:limit]

    def cleanup_old_jobs(self, hours: int = 24):
        """Remove completed/failed jobs older than specified hours"""
        try:
            self._acquire_lock()

            queue_data = self._read_queue()
            cutoff = datetime.now().timestamp() - (hours * 3600)

            new_jobs = []
            removed = 0

            for job_data in queue_data["jobs"]:
                status = job_data.get("status")
                completed_at = job_data.get("completed_at")

                if status in (JobStatus.COMPLETED.value, JobStatus.FAILED.value) and completed_at:
                    try:
                        completed_ts = datetime.fromisoformat(completed_at).timestamp()
                        if completed_ts < cutoff:
                            removed += 1
                            continue
                    except ValueError:
                        pass

                new_jobs.append(job_data)

            if removed > 0:
                queue_data["jobs"] = new_jobs
                self._write_queue(queue_data)
                logger.info(f"Cleaned up {removed} old jobs")

            return removed

        finally:
            self._release_lock()

"""
Job Manager - Track video processing jobs
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
from enum import Enum
import threading


class JobStatus(Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Job:
    """Video processing job"""
    id: str
    video_path: str
    user_id: Optional[str] = None
    brand_id: Optional[str] = None
    options: Dict[str, Any] = field(default_factory=dict)
    status: JobStatus = JobStatus.QUEUED
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    output_paths: List[str] = field(default_factory=list)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'id': self.id,
            'video_path': self.video_path,
            'user_id': self.user_id,
            'brand_id': self.brand_id,
            'options': self.options,
            'status': self.status.value,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'output_paths': self.output_paths,
            'error': self.error,
            'metadata': self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Job':
        """Create Job from dictionary"""
        return cls(
            id=data['id'],
            video_path=data['video_path'],
            user_id=data.get('user_id'),
            brand_id=data.get('brand_id'),
            options=data.get('options', {}),
            status=JobStatus(data.get('status', 'queued')),
            created_at=datetime.fromisoformat(data['created_at']) if data.get('created_at') else datetime.now(),
            started_at=datetime.fromisoformat(data['started_at']) if data.get('started_at') else None,
            completed_at=datetime.fromisoformat(data['completed_at']) if data.get('completed_at') else None,
            output_paths=data.get('output_paths', []),
            error=data.get('error'),
            metadata=data.get('metadata', {})
        )


class JobManager:
    """Manage video processing jobs"""

    def __init__(self, config):
        self.config = config
        self.jobs: Dict[str, Job] = {}
        self.jobs_file = Path('data/jobs.json')
        self.lock = threading.Lock()

        # Load existing jobs
        self._load_jobs()

    def _load_jobs(self):
        """Load jobs from file"""
        if self.jobs_file.exists():
            try:
                with open(self.jobs_file) as f:
                    data = json.load(f)
                    for job_data in data.get('jobs', []):
                        job = Job.from_dict(job_data)
                        self.jobs[job.id] = job
            except Exception as e:
                print(f"Warning: Could not load jobs: {e}")

    def _save_jobs(self):
        """Save jobs to file"""
        self.jobs_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.jobs_file, 'w') as f:
            json.dump({
                'jobs': [job.to_dict() for job in self.jobs.values()]
            }, f, indent=2)

    def create_job(self, video_path: str, user_id: str = None,
                   brand_id: str = None, options: Dict = None) -> Job:
        """Create a new job"""
        # Generate unique job ID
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

        with self.lock:
            self.jobs[job_id] = job
            self._save_jobs()

        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID"""
        return self.jobs.get(job_id)

    def update_job(self, job: Job):
        """Update a job"""
        with self.lock:
            self.jobs[job.id] = job
            self._save_jobs()

    def list_jobs(self, status: JobStatus = None, limit: int = 50) -> List[Job]:
        """List jobs, optionally filtered by status"""
        jobs = list(self.jobs.values())

        if status:
            jobs = [j for j in jobs if j.status == status]

        # Sort by created_at descending
        jobs.sort(key=lambda j: j.created_at, reverse=True)

        return jobs[:limit]

    def cleanup_old_jobs(self, hours: int = 72):
        """Remove old completed/failed jobs"""
        cutoff = datetime.now().timestamp() - (hours * 3600)

        with self.lock:
            to_remove = []
            for job_id, job in self.jobs.items():
                if job.status in (JobStatus.COMPLETED, JobStatus.FAILED):
                    if job.completed_at and job.completed_at.timestamp() < cutoff:
                        to_remove.append(job_id)

            for job_id in to_remove:
                del self.jobs[job_id]

            if to_remove:
                self._save_jobs()

        return len(to_remove)

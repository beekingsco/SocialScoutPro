#!/usr/bin/env python3
"""
Integration test for Social Scout Pro service wiring
"""

import sys
import json
from pathlib import Path

# Add shared module
sys.path.insert(0, str(Path(__file__).parent.parent / "services"))

from shared.job_queue import JobQueue, Job, JobStatus

def test_job_queue():
    """Test the shared job queue"""
    print("Testing Job Queue...")

    queue = JobQueue()

    # Create a test job
    test_job = Job(
        id="test-001",
        video_path="/tmp/test-video.mp4",
        user_id="user-123",
        brand_id="brand-456",
        options={"max_clips": 3}
    )

    # Enqueue
    queue.enqueue(test_job)
    print(f"  ✓ Enqueued job: {test_job.id}")

    # Get job
    retrieved = queue.get_job("test-001")
    assert retrieved is not None, "Job not found"
    assert retrieved.status == JobStatus.PENDING, "Wrong status"
    print(f"  ✓ Retrieved job with status: {retrieved.status.value}")

    # Dequeue (claims job)
    claimed = queue.dequeue()
    assert claimed is not None, "No job to dequeue"
    assert claimed.id == "test-001", "Wrong job dequeued"
    assert claimed.status == JobStatus.PROCESSING, "Not marked processing"
    print(f"  ✓ Dequeued and claimed job: {claimed.id}")

    # Complete
    queue.complete("test-001", result={"clips": ["clip1.mp4", "clip2.mp4"]})
    completed = queue.get_job("test-001")
    assert completed.status == JobStatus.COMPLETED, "Not marked completed"
    print(f"  ✓ Completed job with result")

    # Get stats
    stats = queue.get_pending_count()
    print(f"  ✓ Pending count: {stats}")

    # Cleanup test job
    queue.cleanup_old_jobs(hours=0)
    print(f"  ✓ Cleaned up test job")

    print("  Job Queue: PASSED")
    return True

def test_job_submitter():
    """Test the file watcher's job submitter"""
    print("Testing Job Submitter...")

    sys.path.insert(0, str(Path(__file__).parent.parent / "services/file-watcher"))
    from watcher.job_submitter import JobSubmitter

    submitter = JobSubmitter()

    # Submit a job
    job = submitter.submit(
        video_path="/tmp/test-upload.mp4",
        user_id="test-user",
        options={"source": "test"}
    )

    assert job.id is not None, "No job ID"
    assert job.video_path == "/tmp/test-upload.mp4", "Wrong path"
    print(f"  ✓ Submitted job: {job.id}")

    # Get status
    status = submitter.get_status(job.id)
    assert status is not None, "Job not found"
    print(f"  ✓ Job status: {status.status.value}")

    # Cleanup
    submitter.queue.cleanup_old_jobs(hours=0)
    print(f"  ✓ Cleaned up")

    print("  Job Submitter: PASSED")
    return True

def main():
    print("")
    print("=" * 50)
    print("Social Scout Pro - Integration Tests")
    print("=" * 50)
    print("")

    passed = 0
    failed = 0

    try:
        if test_job_queue():
            passed += 1
    except Exception as e:
        print(f"  Job Queue: FAILED - {e}")
        failed += 1

    print("")

    try:
        if test_job_submitter():
            passed += 1
    except Exception as e:
        print(f"  Job Submitter: FAILED - {e}")
        failed += 1

    print("")
    print("=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)

    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())

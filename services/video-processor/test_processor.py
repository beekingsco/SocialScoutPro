#!/usr/bin/env python3
"""
Test script for Video Processor
"""

import os
import sys
import tempfile
from pathlib import Path

# Add processor module to path
sys.path.insert(0, str(Path(__file__).parent))

def test_config():
    """Test configuration loading"""
    print("Testing configuration...")

    from processor.config import load_config, ProcessorConfig

    config = load_config()

    assert config.profile in ['mac-mini', 'mac-studio'], f"Invalid profile: {config.profile}"
    assert config.max_concurrent_jobs >= 1
    assert config.max_resolution in [1080, 4096]

    print(f"  Profile: {config.profile}")
    print(f"  Max concurrent: {config.max_concurrent_jobs}")
    print(f"  Max resolution: {config.max_resolution}p")
    print(f"  LLM mode: {config.llm_mode}")
    print("  ✓ Config OK")
    return config


def test_job_manager(config):
    """Test job manager"""
    print("\nTesting job manager...")

    from processor.job_manager import JobManager, JobStatus

    manager = JobManager(config)

    # Create a test job
    job = manager.create_job(
        video_path="/tmp/test_video.mp4",
        user_id="test-user",
        options={'max_clips': 3}
    )

    assert job.id is not None
    assert job.status == JobStatus.QUEUED
    assert job.video_path == "/tmp/test_video.mp4"

    print(f"  Created job: {job.id}")

    # Update job
    job.status = JobStatus.PROCESSING
    manager.update_job(job)

    # Retrieve job
    retrieved = manager.get_job(job.id)
    assert retrieved.status == JobStatus.PROCESSING

    print(f"  Updated status: {retrieved.status.value}")
    print("  ✓ Job manager OK")
    return manager


def test_ffmpeg_available():
    """Test that ffmpeg is available"""
    print("\nTesting ffmpeg...")

    import subprocess

    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"  {version_line}")
            print("  ✓ FFmpeg available")
            return True
        else:
            print("  ✗ FFmpeg not working")
            return False

    except FileNotFoundError:
        print("  ✗ FFmpeg not installed")
        print("    Install with: brew install ffmpeg")
        return False


def test_ffprobe_available():
    """Test that ffprobe is available"""
    print("\nTesting ffprobe...")

    import subprocess

    try:
        result = subprocess.run(
            ['ffprobe', '-version'],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"  {version_line}")
            print("  ✓ FFprobe available")
            return True
        else:
            print("  ✗ FFprobe not working")
            return False

    except FileNotFoundError:
        print("  ✗ FFprobe not installed")
        return False


def test_video_analyzer(config):
    """Test video analyzer (basic functionality)"""
    print("\nTesting video analyzer...")

    from processor.video_analyzer import VideoAnalyzer, ClipSuggestion

    analyzer = VideoAnalyzer(config)

    # Test basic clip suggestion structure
    suggestion = ClipSuggestion(
        start_time=10.0,
        end_time=40.0,
        title="Test Clip",
        description="A test clip",
        hook="Check this out!"
    )

    assert suggestion.start_time == 10.0
    assert suggestion.end_time == 40.0
    assert len(suggestion.platforms) > 0

    print(f"  Created test suggestion: {suggestion.title}")
    print(f"  Duration: {suggestion.end_time - suggestion.start_time}s")

    # Check LLM client initialization
    if analyzer.llm_client:
        print(f"  LLM client initialized ({config.llm_mode})")
    else:
        print(f"  LLM client not available (set ANTHROPIC_API_KEY)")

    print("  ✓ Video analyzer OK")
    return analyzer


def test_clip_generator(config):
    """Test clip generator setup"""
    print("\nTesting clip generator...")

    from processor.clip_generator import ClipGenerator

    generator = ClipGenerator(config)

    assert generator.output_dir.exists()
    assert generator.processing_dir.exists()

    print(f"  Output dir: {generator.output_dir}")
    print(f"  Processing dir: {generator.processing_dir}")
    print("  ✓ Clip generator OK")
    return generator


def test_caption_renderer(config):
    """Test caption renderer setup"""
    print("\nTesting caption renderer...")

    from processor.caption_renderer import CaptionRenderer

    renderer = CaptionRenderer(config)

    # Test text escaping
    test_text = "Hello: it's a 'test' with special % chars"
    escaped = renderer._escape_text(test_text)

    assert "\\" in escaped or escaped == test_text.replace(":", "\\:")

    print(f"  Render mode: {config.render_mode}")
    print(f"  Font size: {config.caption_font_size}")
    print("  ✓ Caption renderer OK")
    return renderer


def test_webhooks(config):
    """Test webhook client"""
    print("\nTesting webhook client...")

    from processor.webhooks import WebhookClient

    client = WebhookClient(config)

    # Queue a test webhook (won't actually send unless API is running)
    client.send('test_event', {'message': 'test'})

    print(f"  Webhooks enabled: {client.enabled}")
    print(f"  Webhook URL: {client.webhook_url}")
    print("  ✓ Webhook client OK")

    client.stop()
    return client


def create_test_video():
    """Create a short test video for integration testing"""
    print("\nCreating test video...")

    import subprocess

    test_dir = Path(__file__).parent.parent.parent / 'data' / 'uploads'
    test_dir.mkdir(parents=True, exist_ok=True)

    test_video = test_dir / 'test_sample.mp4'

    if test_video.exists():
        print(f"  Test video already exists: {test_video}")
        return test_video

    # Create a 10-second test video with ffmpeg
    cmd = [
        'ffmpeg', '-y',
        '-f', 'lavfi',
        '-i', 'testsrc2=duration=10:size=1280x720:rate=30',
        '-f', 'lavfi',
        '-i', 'sine=frequency=440:duration=10',
        '-c:v', 'libx264',
        '-c:a', 'aac',
        '-pix_fmt', 'yuv420p',
        '-shortest',
        str(test_video)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and test_video.exists():
            print(f"  Created test video: {test_video}")
            return test_video
        else:
            print(f"  Failed to create test video: {result.stderr[:200]}")
            return None
    except Exception as e:
        print(f"  Error creating test video: {e}")
        return None


def main():
    """Run all tests"""
    print("=" * 50)
    print("Visit First Monday - Video Processor Tests")
    print("=" * 50)

    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)

    passed = 0
    failed = 0

    # Test configuration
    try:
        config = test_config()
        passed += 1
    except Exception as e:
        print(f"  ✗ Config test failed: {e}")
        failed += 1
        return

    # Test job manager
    try:
        test_job_manager(config)
        passed += 1
    except Exception as e:
        print(f"  ✗ Job manager test failed: {e}")
        failed += 1

    # Test ffmpeg
    if test_ffmpeg_available():
        passed += 1
    else:
        failed += 1

    # Test ffprobe
    if test_ffprobe_available():
        passed += 1
    else:
        failed += 1

    # Test video analyzer
    try:
        test_video_analyzer(config)
        passed += 1
    except Exception as e:
        print(f"  ✗ Video analyzer test failed: {e}")
        failed += 1

    # Test clip generator
    try:
        test_clip_generator(config)
        passed += 1
    except Exception as e:
        print(f"  ✗ Clip generator test failed: {e}")
        failed += 1

    # Test caption renderer
    try:
        test_caption_renderer(config)
        passed += 1
    except Exception as e:
        print(f"  ✗ Caption renderer test failed: {e}")
        failed += 1

    # Test webhooks
    try:
        test_webhooks(config)
        passed += 1
    except Exception as e:
        print(f"  ✗ Webhook test failed: {e}")
        failed += 1

    # Create test video if ffmpeg available
    if failed == 0 or (passed >= 6):
        create_test_video()

    # Summary
    print("\n" + "=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)

    if failed == 0:
        print("\n✓ All tests passed!")
        print("\nTo test with a real video:")
        print("  1. Drop a video in data/uploads/")
        print("  2. Run: python services/video-processor/main.py")
    else:
        print("\n⚠ Some tests failed - check output above")

    return failed == 0


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)

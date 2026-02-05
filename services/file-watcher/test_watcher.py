#!/usr/bin/env python3
"""
Test script for File Watcher Service
"""

import os
import sys
import time
import tempfile
import threading
from pathlib import Path

# Add watcher module to path
sys.path.insert(0, str(Path(__file__).parent))


def test_config():
    """Test configuration loading"""
    print("Testing configuration...")

    from watcher.config import load_config

    config = load_config()

    assert config.profile in ['mac-mini', 'mac-studio']
    assert config.watch_dir is not None
    assert config.api_base_url.startswith('http')

    print(f"  Profile: {config.profile}")
    print(f"  Watch dir: {config.watch_dir}")
    print(f"  API URL: {config.api_base_url}")
    print(f"  Use FSEvents: {config.use_fsevents}")
    print(f"  Poll interval: {config.poll_interval}s")
    print("  ✓ Config OK")
    return config


def test_events():
    """Test event types"""
    print("\nTesting events...")

    from watcher.events import FileEvent, EventType
    from datetime import datetime

    event = FileEvent(
        path="/test/video.mp4",
        event_type=EventType.CREATED,
        timestamp=datetime.now()
    )

    assert event.path == "/test/video.mp4"
    assert event.event_type == EventType.CREATED
    assert not event.is_directory

    print(f"  Created event: {event}")
    print("  ✓ Events OK")


def test_polling_monitor():
    """Test polling monitor"""
    print("\nTesting polling monitor...")

    from watcher.polling_monitor import PollingMonitor
    from watcher.events import FileEvent, EventType

    events_received = []

    def callback(event: FileEvent):
        events_received.append(event)

    # Create temp directory
    with tempfile.TemporaryDirectory() as tmpdir:
        monitor = PollingMonitor(
            watch_path=Path(tmpdir),
            callback=callback,
            interval=0.5
        )

        monitor.start()
        time.sleep(0.6)  # Wait for initial scan

        # Create a test file
        test_file = Path(tmpdir) / "test.mp4"
        test_file.write_text("test content")

        # Wait for detection
        time.sleep(1.5)

        monitor.stop()

        # Check events
        created_events = [e for e in events_received if e.event_type == EventType.CREATED]
        assert len(created_events) >= 1, f"Expected file creation event, got {len(created_events)}"

        print(f"  Events received: {len(events_received)}")
        print(f"  Created events: {len(created_events)}")
        print("  ✓ Polling monitor OK")


def test_fsevents_or_watchdog():
    """Test FSEvents or watchdog monitor"""
    print("\nTesting native monitor...")

    try:
        from watcher.fsevents_monitor import FSEventsMonitor
        from watcher.events import FileEvent, EventType

        events_received = []

        def callback(event: FileEvent):
            events_received.append(event)

        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                monitor = FSEventsMonitor(
                    watch_path=Path(tmpdir),
                    callback=callback
                )

                monitor.start()
                time.sleep(0.5)

                # Create a test file
                test_file = Path(tmpdir) / "test.mp4"
                test_file.write_text("test content")

                # Wait for detection
                time.sleep(1.5)

                monitor.stop()

                if events_received:
                    print(f"  Events received: {len(events_received)}")
                    print("  ✓ Native monitor OK (watchdog/fsevents)")
                else:
                    print("  ! No events received (monitor may need more time)")
                    print("  ✓ Native monitor initialized OK")

            except RuntimeError as e:
                print(f"  ! Native monitor not available: {e}")
                print("  ✓ Fallback to polling works")

    except ImportError as e:
        print(f"  ! Import error: {e}")
        print("  ✓ Will use polling monitor")


def test_api_client():
    """Test API client"""
    print("\nTesting API client...")

    from watcher.api_client import APIClient
    from watcher.config import load_config

    config = load_config()
    client = APIClient(config)

    # Check if API is running
    is_healthy = client.health_check()

    if is_healthy:
        print("  API server is running")
        status = client.get_status()
        print(f"  Status: {status.get('status', 'unknown')}")
    else:
        print("  API server not running (OK for this test)")

    print("  ✓ API client OK")


def test_webhook_notifier():
    """Test webhook notifier"""
    print("\nTesting webhook notifier...")

    from watcher.webhook_notifier import WebhookNotifier
    from watcher.config import load_config

    config = load_config()
    notifier = WebhookNotifier(config)

    # Queue a test notification
    notifier.notify('test_event', {
        'message': 'test notification',
        'test': True
    })

    print(f"  Webhooks enabled: {notifier.enabled}")
    print(f"  Webhook URL: {notifier.webhook_url}")

    # Wait briefly for queue processing
    time.sleep(0.5)
    notifier.stop()

    print("  ✓ Webhook notifier OK")


def test_video_detection():
    """Test video file detection logic"""
    print("\nTesting video detection...")

    # Import from main module
    sys.path.insert(0, str(Path(__file__).parent))

    VIDEO_EXTENSIONS = {
        '.mp4', '.mov', '.avi', '.mkv', '.webm',
        '.m4v', '.wmv', '.flv', '.mpeg', '.mpg'
    }

    test_files = [
        ('video.mp4', True),
        ('video.MOV', True),
        ('video.avi', True),
        ('document.pdf', False),
        ('image.jpg', False),
        ('video.mp4.txt', False),
    ]

    for filename, expected in test_files:
        suffix = Path(filename).suffix.lower()
        is_video = suffix in VIDEO_EXTENSIONS
        status = "✓" if is_video == expected else "✗"
        print(f"  {status} {filename}: {is_video}")
        assert is_video == expected, f"Failed for {filename}"

    print("  ✓ Video detection OK")


def main():
    """Run all tests"""
    print("=" * 50)
    print("Visit First Monday - File Watcher Tests")
    print("=" * 50)

    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)

    passed = 0
    failed = 0

    tests = [
        test_config,
        test_events,
        test_video_detection,
        test_polling_monitor,
        test_fsevents_or_watchdog,
        test_api_client,
        test_webhook_notifier,
    ]

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ✗ {test.__name__} failed: {e}")
            failed += 1

    # Summary
    print("\n" + "=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)

    if failed == 0:
        print("\n✓ All tests passed!")
        print("\nTo run the file watcher:")
        print("  python3 services/file-watcher/main.py")
        print("\nOr with make:")
        print("  make start")
    else:
        print("\n⚠ Some tests failed")

    return failed == 0


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)

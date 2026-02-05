#!/usr/bin/env python3
"""
Visit First Monday - File Watcher Service
Monitors uploads directory and triggers video processing
"""

import os
import sys
import json
import time
import signal
import logging
import hashlib
import threading
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, Set, Optional, Callable
from enum import Enum

# Add parent directory for shared modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from watcher.config import WatcherConfig, load_config
from watcher.events import FileEvent, EventType
from watcher.fsevents_monitor import FSEventsMonitor
from watcher.polling_monitor import PollingMonitor
from watcher.api_client import APIClient
from watcher.webhook_notifier import WebhookNotifier

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/file-watcher.log')
    ]
)
logger = logging.getLogger('file-watcher')


# Supported video extensions
VIDEO_EXTENSIONS = {
    '.mp4', '.mov', '.avi', '.mkv', '.webm',
    '.m4v', '.wmv', '.flv', '.mpeg', '.mpg'
}


class FileWatcherService:
    """Main file watcher service"""

    def __init__(self, config: WatcherConfig):
        self.config = config
        self.running = False

        # Track files being processed
        self.processing_files: Set[str] = set()
        self.processed_files: Dict[str, datetime] = {}
        self.file_checksums: Dict[str, str] = {}

        # Debounce tracking (avoid duplicate events)
        self.pending_events: Dict[str, float] = {}
        self.debounce_seconds = 2.0

        # Initialize components
        self.api_client = APIClient(config)
        self.webhook_notifier = WebhookNotifier(config)

        # Choose monitor based on config
        if config.use_fsevents:
            try:
                self.monitor = FSEventsMonitor(
                    watch_path=config.watch_dir,
                    callback=self._on_file_event
                )
                logger.info("Using FSEvents monitor (native macOS)")
            except Exception as e:
                logger.warning(f"FSEvents not available: {e}, falling back to polling")
                self.monitor = PollingMonitor(
                    watch_path=config.watch_dir,
                    callback=self._on_file_event,
                    interval=config.poll_interval
                )
        else:
            self.monitor = PollingMonitor(
                watch_path=config.watch_dir,
                callback=self._on_file_event,
                interval=config.poll_interval
            )
            logger.info(f"Using polling monitor (interval: {config.poll_interval}s)")

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        logger.info(f"File Watcher initialized")
        logger.info(f"Watch directory: {config.watch_dir}")

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info("Shutdown signal received")
        self.stop()

    def start(self):
        """Start the file watcher service"""
        self.running = True
        logger.info("File Watcher Service starting...")

        # Ensure watch directory exists
        self.config.watch_dir.mkdir(parents=True, exist_ok=True)

        # Scan for existing files
        self._scan_existing_files()

        # Start the monitor
        self.monitor.start()

        # Start debounce processor
        self._start_debounce_processor()

        logger.info(f"Watching: {self.config.watch_dir}")
        logger.info("Drop video files to trigger processing")

        # Keep main thread alive
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            pass

    def stop(self):
        """Stop the service"""
        self.running = False
        self.monitor.stop()
        logger.info("File Watcher Service stopped")

    def _scan_existing_files(self):
        """Scan for existing video files on startup"""
        logger.info("Scanning for existing files...")

        for file_path in self.config.watch_dir.iterdir():
            if file_path.is_file() and self._is_video_file(file_path):
                # Check if already processed
                checksum = self._get_file_checksum(file_path)

                if self._should_process_file(file_path, checksum):
                    logger.info(f"Found unprocessed file: {file_path.name}")
                    self._queue_file_for_processing(file_path)
                else:
                    logger.debug(f"Skipping already processed: {file_path.name}")

    def _on_file_event(self, event: FileEvent):
        """Handle file system event"""
        file_path = Path(event.path)

        # Only process video files
        if not self._is_video_file(file_path):
            return

        logger.debug(f"Event: {event.event_type.value} - {file_path.name}")

        if event.event_type in (EventType.CREATED, EventType.MODIFIED):
            # Debounce: wait for file to finish writing
            self.pending_events[str(file_path)] = time.time()

        elif event.event_type == EventType.DELETED:
            # File removed - cancel any pending processing
            self.pending_events.pop(str(file_path), None)
            self.processing_files.discard(str(file_path))

    def _start_debounce_processor(self):
        """Start background thread to process debounced events"""
        def processor():
            while self.running:
                try:
                    self._process_pending_events()
                except Exception as e:
                    logger.error(f"Debounce processor error: {e}")
                time.sleep(0.5)

        thread = threading.Thread(target=processor, daemon=True, name='debounce')
        thread.start()

    def _process_pending_events(self):
        """Process events that have been debounced"""
        now = time.time()
        ready_files = []

        # Find files ready to process (no events for debounce period)
        for file_path, last_event_time in list(self.pending_events.items()):
            if now - last_event_time >= self.debounce_seconds:
                ready_files.append(file_path)

        # Process ready files
        for file_path in ready_files:
            self.pending_events.pop(file_path, None)
            path = Path(file_path)

            if path.exists() and self._is_file_complete(path):
                self._queue_file_for_processing(path)

    def _is_video_file(self, path: Path) -> bool:
        """Check if file is a video based on extension"""
        return path.suffix.lower() in VIDEO_EXTENSIONS

    def _is_file_complete(self, path: Path) -> bool:
        """Check if file has finished writing"""
        try:
            # Check if file size is stable
            size1 = path.stat().st_size
            time.sleep(0.5)
            size2 = path.stat().st_size

            if size1 != size2:
                logger.debug(f"File still writing: {path.name}")
                return False

            # Check if file is readable
            with open(path, 'rb') as f:
                f.read(1024)

            return True

        except (IOError, OSError) as e:
            logger.debug(f"File not ready: {path.name} - {e}")
            return False

    def _get_file_checksum(self, path: Path) -> str:
        """Calculate file checksum for deduplication"""
        try:
            hasher = hashlib.md5()
            with open(path, 'rb') as f:
                # Read first and last 1MB for quick checksum
                hasher.update(f.read(1024 * 1024))
                f.seek(-min(1024 * 1024, path.stat().st_size), 2)
                hasher.update(f.read())
            return hasher.hexdigest()
        except Exception as e:
            logger.warning(f"Could not calculate checksum: {e}")
            return ""

    def _should_process_file(self, path: Path, checksum: str) -> bool:
        """Determine if file should be processed"""
        file_key = str(path)

        # Already being processed
        if file_key in self.processing_files:
            return False

        # Already processed with same checksum
        if checksum and self.file_checksums.get(file_key) == checksum:
            return False

        return True

    def _queue_file_for_processing(self, path: Path):
        """Queue file for video processing"""
        file_key = str(path)

        # Mark as processing
        self.processing_files.add(file_key)

        # Calculate checksum
        checksum = self._get_file_checksum(path)
        self.file_checksums[file_key] = checksum

        logger.info(f"New video detected: {path.name}")
        logger.info(f"  Size: {path.stat().st_size / 1024 / 1024:.1f} MB")

        # Notify webhook
        self.webhook_notifier.notify('file_detected', {
            'file_name': path.name,
            'file_path': str(path),
            'file_size': path.stat().st_size,
            'checksum': checksum
        })

        # Submit to API for processing
        try:
            result = self.api_client.process_video(
                video_path=str(path),
                options={
                    'source': 'file-watcher',
                    'checksum': checksum
                }
            )

            if result.get('job_id'):
                logger.info(f"  Queued job: {result['job_id']}")

                self.webhook_notifier.notify('processing_queued', {
                    'file_name': path.name,
                    'job_id': result['job_id']
                })
            else:
                logger.warning(f"  Failed to queue: {result.get('error', 'Unknown error')}")
                self.processing_files.discard(file_key)

        except Exception as e:
            logger.error(f"  API error: {e}")
            self.processing_files.discard(file_key)

            self.webhook_notifier.notify('processing_error', {
                'file_name': path.name,
                'error': str(e)
            })

    def mark_complete(self, file_path: str):
        """Mark a file as completely processed"""
        self.processing_files.discard(file_path)
        self.processed_files[file_path] = datetime.now()
        logger.info(f"Processing complete: {Path(file_path).name}")


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════╗
    ║   Visit First Monday - File Watcher           ║
    ╚═══════════════════════════════════════════════╝
    """)

    # Ensure logs directory exists
    Path('logs').mkdir(exist_ok=True)

    # Load configuration
    config = load_config()

    # Create and start service
    service = FileWatcherService(config)

    try:
        service.start()
    except KeyboardInterrupt:
        pass
    finally:
        service.stop()


if __name__ == '__main__':
    main()

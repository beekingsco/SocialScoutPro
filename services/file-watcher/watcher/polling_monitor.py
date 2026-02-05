"""
Polling Monitor - Fallback file system monitoring using polling
"""

import os
import threading
import logging
import time
from pathlib import Path
from datetime import datetime
from typing import Callable, Dict, Optional

from .events import FileEvent, EventType

logger = logging.getLogger('file-watcher.polling')


class PollingMonitor:
    """
    Monitor directory using polling.
    Works on all platforms but less efficient than native monitoring.
    """

    def __init__(self, watch_path: Path, callback: Callable[[FileEvent], None],
                 interval: float = 2.0):
        self.watch_path = Path(watch_path)
        self.callback = callback
        self.interval = interval
        self.running = False

        self._thread: Optional[threading.Thread] = None
        self._file_states: Dict[str, dict] = {}

    def start(self):
        """Start polling monitor"""
        self.running = True

        # Ensure directory exists
        self.watch_path.mkdir(parents=True, exist_ok=True)

        # Get initial state
        self._scan_directory()

        # Start polling thread
        self._thread = threading.Thread(
            target=self._poll_loop,
            daemon=True,
            name='polling-monitor'
        )
        self._thread.start()

        logger.info(f"Polling monitor started (interval: {self.interval}s)")

    def stop(self):
        """Stop polling monitor"""
        self.running = False
        if self._thread:
            self._thread.join(timeout=self.interval + 1)
        logger.info("Polling monitor stopped")

    def _poll_loop(self):
        """Main polling loop"""
        while self.running:
            try:
                self._check_for_changes()
            except Exception as e:
                logger.error(f"Polling error: {e}")

            time.sleep(self.interval)

    def _scan_directory(self) -> Dict[str, dict]:
        """Scan directory and return file states"""
        states = {}

        try:
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    try:
                        stat = entry.stat()
                        states[entry.path] = {
                            'mtime': stat.st_mtime,
                            'size': stat.st_size,
                            'name': entry.name
                        }
                    except OSError:
                        pass
        except OSError as e:
            logger.warning(f"Could not scan directory: {e}")

        return states

    def _check_for_changes(self):
        """Check for file system changes"""
        current_states = self._scan_directory()

        # Check for new and modified files
        for path, state in current_states.items():
            if path not in self._file_states:
                # New file
                self._dispatch_event(FileEvent(
                    path=path,
                    event_type=EventType.CREATED,
                    timestamp=datetime.now()
                ))
            else:
                # Check if modified
                old_state = self._file_states[path]
                if (state['mtime'] != old_state['mtime'] or
                    state['size'] != old_state['size']):
                    self._dispatch_event(FileEvent(
                        path=path,
                        event_type=EventType.MODIFIED,
                        timestamp=datetime.now()
                    ))

        # Check for deleted files
        for path in self._file_states:
            if path not in current_states:
                self._dispatch_event(FileEvent(
                    path=path,
                    event_type=EventType.DELETED,
                    timestamp=datetime.now()
                ))

        # Update state
        self._file_states = current_states

    def _dispatch_event(self, event: FileEvent):
        """Dispatch event to callback"""
        try:
            self.callback(event)
        except Exception as e:
            logger.error(f"Event callback error: {e}")

"""
FSEvents Monitor - Native macOS file system monitoring
Uses the fsevents library for efficient watching
"""

import os
import threading
import logging
from pathlib import Path
from datetime import datetime
from typing import Callable, Optional

from .events import FileEvent, EventType

logger = logging.getLogger('file-watcher.fsevents')


class FSEventsMonitor:
    """
    Monitor directory using macOS FSEvents API.
    Falls back to polling if fsevents is not available.
    """

    def __init__(self, watch_path: Path, callback: Callable[[FileEvent], None]):
        self.watch_path = Path(watch_path)
        self.callback = callback
        self.running = False
        self._observer = None
        self._thread: Optional[threading.Thread] = None

        # Track file states for change detection
        self._file_states: dict = {}

        # Try to import fsevents
        try:
            import fsevents
            self._fsevents = fsevents
            self._use_native = True
            logger.info("Native FSEvents available")
        except ImportError:
            logger.info("fsevents not installed, using watchdog")
            try:
                from watchdog.observers import Observer
                from watchdog.events import FileSystemEventHandler
                self._watchdog_observer = Observer
                self._watchdog_handler = FileSystemEventHandler
                self._use_native = False
            except ImportError:
                raise RuntimeError("Neither fsevents nor watchdog available")

    def start(self):
        """Start monitoring"""
        self.running = True

        # Ensure directory exists
        self.watch_path.mkdir(parents=True, exist_ok=True)

        # Initialize file states
        self._scan_initial_state()

        if self._use_native:
            self._start_fsevents()
        else:
            self._start_watchdog()

        logger.info(f"Started monitoring: {self.watch_path}")

    def stop(self):
        """Stop monitoring"""
        self.running = False

        if self._use_native:
            self._stop_fsevents()
        else:
            self._stop_watchdog()

        logger.info("Stopped monitoring")

    def _scan_initial_state(self):
        """Scan directory to establish initial file states"""
        for path in self.watch_path.iterdir():
            if path.is_file():
                try:
                    stat = path.stat()
                    self._file_states[str(path)] = {
                        'mtime': stat.st_mtime,
                        'size': stat.st_size
                    }
                except OSError:
                    pass

    def _start_fsevents(self):
        """Start native FSEvents monitoring"""
        def observer_callback(event):
            self._handle_fsevents_event(event)

        # Create observer
        self._observer = self._fsevents.Observer()
        self._observer.schedule(
            self._fsevents.Stream(
                observer_callback,
                str(self.watch_path),
                file_events=True
            )
        )

        # Start in thread
        self._thread = threading.Thread(
            target=self._observer.run,
            daemon=True,
            name='fsevents-observer'
        )
        self._thread.start()

    def _stop_fsevents(self):
        """Stop FSEvents monitoring"""
        if self._observer:
            self._observer.stop()
            if self._thread:
                self._thread.join(timeout=2)

    def _handle_fsevents_event(self, event):
        """Handle raw FSEvents event"""
        if not self.running:
            return

        path = event.name
        flags = event.flags

        # Determine event type from flags
        if flags & self._fsevents.IN_CREATE:
            event_type = EventType.CREATED
        elif flags & self._fsevents.IN_MODIFY:
            event_type = EventType.MODIFIED
        elif flags & self._fsevents.IN_DELETE:
            event_type = EventType.DELETED
        elif flags & self._fsevents.IN_MOVED_FROM:
            event_type = EventType.MOVED
        else:
            event_type = EventType.MODIFIED

        # Create and dispatch event
        file_event = FileEvent(
            path=path,
            event_type=event_type,
            timestamp=datetime.now(),
            is_directory=os.path.isdir(path) if os.path.exists(path) else False
        )

        self._dispatch_event(file_event)

    def _start_watchdog(self):
        """Start watchdog-based monitoring"""
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler, FileSystemEvent

        monitor = self

        class Handler(FileSystemEventHandler):
            def on_created(self, event: FileSystemEvent):
                if not event.is_directory:
                    monitor._dispatch_event(FileEvent(
                        path=event.src_path,
                        event_type=EventType.CREATED,
                        timestamp=datetime.now()
                    ))

            def on_modified(self, event: FileSystemEvent):
                if not event.is_directory:
                    monitor._dispatch_event(FileEvent(
                        path=event.src_path,
                        event_type=EventType.MODIFIED,
                        timestamp=datetime.now()
                    ))

            def on_deleted(self, event: FileSystemEvent):
                if not event.is_directory:
                    monitor._dispatch_event(FileEvent(
                        path=event.src_path,
                        event_type=EventType.DELETED,
                        timestamp=datetime.now()
                    ))

            def on_moved(self, event: FileSystemEvent):
                if not event.is_directory:
                    monitor._dispatch_event(FileEvent(
                        path=event.dest_path,
                        event_type=EventType.MOVED,
                        timestamp=datetime.now(),
                        old_path=event.src_path
                    ))

        self._observer = Observer()
        self._observer.schedule(Handler(), str(self.watch_path), recursive=False)
        self._observer.start()

    def _stop_watchdog(self):
        """Stop watchdog monitoring"""
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=2)

    def _dispatch_event(self, event: FileEvent):
        """Dispatch event to callback"""
        try:
            self.callback(event)
        except Exception as e:
            logger.error(f"Event callback error: {e}")

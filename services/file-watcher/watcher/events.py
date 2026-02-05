"""
File system event definitions
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class EventType(Enum):
    """Type of file system event"""
    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"
    MOVED = "moved"
    RENAMED = "renamed"


@dataclass
class FileEvent:
    """Represents a file system event"""
    path: str
    event_type: EventType
    timestamp: datetime
    is_directory: bool = False
    old_path: Optional[str] = None  # For move/rename events

    def __str__(self):
        return f"FileEvent({self.event_type.value}: {self.path})"

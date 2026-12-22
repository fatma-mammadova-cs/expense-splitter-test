"""Shared in-memory storage (Singleton design pattern)."""
import threading
from itertools import count


class Storage:
    """Holds all groups. Every call to Storage() returns the same object."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:  # two requests must not create two instances
            if cls._instance is None:
                instance = super().__new__(cls)
                instance.clear()
                cls._instance = instance
        return cls._instance

    def clear(self):
        """Delete all data (used by the tests)."""
        self.groups = {}
        self.group_ids = count(1)
        self.expense_ids = count(1)

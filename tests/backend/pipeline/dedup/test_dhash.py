import pytest
from pathlib import Path
from backend.pipeline.dedup.dhash import DHashDeduplicator

class TestDHashDeduplicator:
    def test_name(self):
        dedup = DHashDeduplicator()
        assert dedup.name() == "dhash"
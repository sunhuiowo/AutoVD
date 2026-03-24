import pytest
from backend.pipeline.dedup.base import BaseDeduplicator, DedupResult

class TestBaseDeduplicator:
    def test_abstract_class_cannot_be_instantiated(self):
        with pytest.raises(TypeError):
            BaseDeduplicator()

class TestDedupResult:
    def test_dedup_result_creation(self):
        result = DedupResult(
            original_path="test.jpg",
            duplicate_of="original.jpg",
            method="phash",
            similarity=0.95
        )
        assert result.original_path == "test.jpg"
        assert result.duplicate_of == "original.jpg"
        assert result.method == "phash"
        assert result.similarity == 0.95
import pytest
from pathlib import Path
from backend.pipeline.dedup.ahash import AHashDeduplicator

class TestAHashDeduplicator:
    def test_name(self):
        dedup = AHashDeduplicator()
        assert dedup.name() == "ahash"

    def test_ahash_computation(self):
        from PIL import Image
        import tempfile

        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            img = Image.new('RGB', (100, 100), color='red')
            img.save(f.name)
            f.seek(0)

            dedup = AHashDeduplicator()
            hash_result = dedup.compute_hash(f.name)

            assert isinstance(hash_result, str)
            assert len(hash_result) == 16  # AHash 是 64 位，16 字符

            Path(f.name).unlink()
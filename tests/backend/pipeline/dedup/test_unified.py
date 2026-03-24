import pytest
from backend.pipeline.dedup.unified import UnifiedDeduplicator

class TestUnifiedDeduplicator:
    def test_intersection_strategy(self):
        """测试交集策略：只有所有方法都标记为重复才移除"""
        config = {
            'methods': [
                {'id': 'ahash', 'enabled': True, 'params': {'threshold': 10}},
                {'id': 'dhash', 'enabled': True, 'params': {'threshold': 10}},
            ]
        }

        dedup = UnifiedDeduplicator(config)

        # Mock 各个方法的结果
        dedup.methods = [
            MockMethod({'dup1.jpg', 'dup2.jpg'}),  # ahash 标记 dup1, dup2
            MockMethod({'dup1.jpg', 'dup3.jpg'}),  # dhash 标记 dup1, dup3
        ]

        result = dedup.deduplicate([])
        # 交集应该只有 dup1.jpg
        assert 'dup1.jpg' in result
        assert 'dup2.jpg' not in result
        assert 'dup3.jpg' not in result

    def test_no_methods_enabled(self):
        """测试没有启用任何方法的情况"""
        config = {
            'methods': [
                {'id': 'ahash', 'enabled': False, 'params': {'threshold': 10}},
                {'id': 'dhash', 'enabled': False, 'params': {'threshold': 10}},
            ]
        }
        dedup = UnifiedDeduplicator(config)
        result = dedup.deduplicate([])
        assert result == []

class MockMethod:
    def __init__(self, removed_set):
        self.removed_set = removed_set

    def find_duplicates(self, images):
        return self.removed_set
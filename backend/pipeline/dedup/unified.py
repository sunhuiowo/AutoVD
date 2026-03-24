from typing import List, Set, Dict, Any
from .base import BaseDeduplicator
from .registry import DedupRegistry

class UnifiedDeduplicator:
    """
    统一去重器，支持多种去重方法
    使用交集策略：只有当 ALL 启用的方法都认为某图片是重复时，才移除
    """

    def __init__(self, config: Dict[str, Any]):
        self.methods: List[BaseDeduplicator] = []

        for method_cfg in config.get('methods', []):
            if method_cfg.get('enabled', False):
                method = DedupRegistry.get(
                    method_cfg['id'],
                    **method_cfg.get('params', {})
                )
                self.methods.append(method)

    def deduplicate(self, images: List[Dict[str, Any]]) -> List[str]:
        """
        执行去重，返回需要移除的图片路径列表
        使用交集策略
        """
        if not self.methods:
            return []

        # 获取每个方法的重复集合
        method_results: List[Set[str]] = []
        for method in self.methods:
            removed = method.find_duplicates(images)
            method_results.append(set(removed))

        # 取交集
        to_remove = method_results[0]
        for result_set in method_results[1:]:
            to_remove = to_remove.intersection(result_set)

        return list(to_remove)
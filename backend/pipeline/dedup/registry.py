from typing import Dict, Type, List
from .base import BaseDeduplicator
from .ahash import AHashDeduplicator
from .dhash import DHashDeduplicator

class DedupRegistry:
    """去重方法注册表"""

    _methods: Dict[str, Type[BaseDeduplicator]] = {}

    @classmethod
    def register(cls, name: str, method_class: Type[BaseDeduplicator]):
        cls._methods[name] = method_class

    @classmethod
    def get(cls, name: str, **kwargs) -> BaseDeduplicator:
        if name not in cls._methods:
            raise ValueError(f"Unknown dedup method: {name}")
        return cls._methods[name](**kwargs)

    @classmethod
    def list_methods(cls) -> List[str]:
        return list(cls._methods.keys())

# 注册默认方法
DedupRegistry.register('ahash', AHashDeduplicator)
DedupRegistry.register('dhash', DHashDeduplicator)
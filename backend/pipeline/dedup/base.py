from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Set

@dataclass
class DedupResult:
    """去重结果"""
    original_path: str
    duplicate_of: str
    method: str
    similarity: float = 1.0

class BaseDeduplicator(ABC):
    """去重方法基类"""

    def __init__(self, threshold: float = 10):
        self.threshold = threshold

    @abstractmethod
    def name(self) -> str:
        """返回方法名称"""
        pass

    @abstractmethod
    def compute_hash(self, image_path: str) -> str:
        """计算图片哈希"""
        pass

    @abstractmethod
    def find_duplicates(self, images: List[dict]) -> Set[str]:
        """返回需要移除的图片路径集合"""
        pass

    def _hamming_distance(self, hash1: str, hash2: str) -> int:
        """计算两个哈希的汉明距离"""
        return bin(int(hash1, 16) ^ int(hash2, 16)).count("1")
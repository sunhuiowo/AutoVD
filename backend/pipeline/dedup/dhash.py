from PIL import Image
import imagehash
from typing import List, Set
from .base import BaseDeduplicator

class DHashDeduplicator(BaseDeduplicator):
    """Difference Hash 去重"""

    def name(self) -> str:
        return "dhash"

    def compute_hash(self, image_path: str) -> str:
        """计算 DHash"""
        img = Image.open(image_path).convert('RGB')
        return str(imagehash.dhash(img))

    def find_duplicates(self, images: List[dict]) -> Set[str]:
        """查找重复图片"""
        hash_map = {}
        duplicates = set()

        for img_info in images:
            try:
                img_hash = self.compute_hash(img_info['image_path'])
                img_path = str(img_info['image_path'])

                for existing_path, existing_hash in hash_map.items():
                    if self._hamming_distance(img_hash, existing_hash) <= self.threshold:
                        duplicates.add(img_path)
                        break

                if img_path not in duplicates:
                    hash_map[img_path] = img_hash
            except Exception:
                continue

        return duplicates
"""Pool manager - manages class-based data pools"""
import json
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass

from core.config import settings
from converters.base import BoundingBox


@dataclass
class ImageAnnotation:
    """Image with its annotations"""
    image_name: str
    image_path: str
    width: int
    height: int
    bboxes: List[BoundingBox]


class PoolManager:
    """Manages class data pools organized by concatenated class names"""

    def __init__(self):
        # Use config's data_root to match Pipeline's pool location
        from pipeline.utils.config import load_config, get_pool_root
        # Use backend/'s parent as PROJECT_ROOT (same as other modules)
        PROJECT_ROOT = Path(__file__).parent.parent.parent
        config = load_config(str(PROJECT_ROOT / "config.yaml"))
        # Resolve data_root to absolute path to avoid relative path issues
        data_root = Path(config["data_root"])
        if not data_root.is_absolute():
            data_root = (PROJECT_ROOT / data_root).resolve()
        self.pools_dir = data_root
        self.pools_dir.mkdir(parents=True, exist_ok=True)
        self.meta_file = self.pools_dir / "pools_metadata.json"
        self._load_metadata()

    def _load_metadata(self):
        if self.meta_file.exists():
            with open(self.meta_file) as f:
                self.metadata = json.load(f)
        else:
            self.metadata = {}

    def _save_metadata(self):
        with open(self.meta_file, "w") as f:
            json.dump(self.metadata, f, indent=2)

    def _generate_pool_name(self, classes: List[str]) -> str:
        """Generate pool name from sorted class names"""
        return "-".join(sorted(classes))

    def get_all_pools(self) -> List[dict]:
        """List all pools with statistics"""
        pools = []
        for pool_name, meta in self.metadata.items():
            pool_path = self._get_pool_path(pool_name)
            stats = self._get_pool_stats(pool_name)

            # Build datasets array from metadata
            datasets = []
            for ds_name, ds_info in meta.get("datasets", {}).items():
                datasets.append({
                    "name": ds_name,
                    "image_count": ds_info.get("image_count", 0)
                })

            pools.append({
                "name": pool_name,
                "classes": meta.get("classes", []),
                "image_count": stats["image_count"],
                "created_at": meta.get("created_at"),
                "datasets": datasets,
                **stats
            })
        return pools

    def _get_pool_path(self, pool_name: str) -> Path:
        """Get the actual pool directory path (with pool_ prefix)"""
        return self.pools_dir / f"pool_{pool_name}"

    def _get_pool_stats(self, pool_name: str) -> Dict:
        """Get statistics for a pool"""
        pool_path = self._get_pool_path(pool_name)
        if not pool_path.exists():
            return {"image_count": 0, "class_count": 0, "dataset_count": 0}

        image_count = 0
        dataset_count = 0

        # Read from filtered/ directory (Phase 2 output)
        filtered_dir = pool_path / "filtered"
        if filtered_dir.exists():
            for dataset_subdir in filtered_dir.iterdir():
                if dataset_subdir.is_dir():
                    dataset_count += 1
                    labels_dir = dataset_subdir / "labels"
                    if labels_dir.exists():
                        image_count += len(list(labels_dir.glob("*.txt")))

        return {
            "image_count": image_count,
            "class_count": len(self.metadata.get(pool_name, {}).get("classes", [])),
            "dataset_count": dataset_count
        }

    def get_pool(self, pool_name: str) -> Optional[dict]:
        """Get pool details"""
        if pool_name not in self.metadata:
            return None

        meta = self.metadata[pool_name].copy()
        meta["name"] = pool_name
        meta.update(self._get_pool_stats(pool_name))
        return meta

    def filter_pool(self, pool_name: str, min_bbox_size: float = 0.01,
                    max_bboxes_per_image: Optional[int] = None,
                    dedup_config: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
        """Filter annotations in a pool, optionally with image dedup"""
        pool_path = self._get_pool_path(pool_name)
        if not pool_path.exists():
            return {"annotations_removed": 0, "images_removed": 0}

        removed_count = 0
        images_removed = 0

        # Read from filtered/ directory (Phase 2 output)
        filtered_dir = pool_path / "filtered"
        if filtered_dir.exists():
            for dataset_subdir in filtered_dir.iterdir():
                if not dataset_subdir.is_dir():
                    continue
                labels_dir = dataset_subdir / "labels"
                images_dir = dataset_subdir / "images"
                if not labels_dir.exists():
                    continue

                for label_file in labels_dir.glob("*.txt"):
                    with open(label_file) as f:
                        lines = f.readlines()

                    filtered_lines = []
                    for line in lines:
                        parts = line.strip().split()
                        if len(parts) < 5:
                            continue

                        class_id = int(parts[0])
                        cx, cy, w, h = map(float, parts[1:5])

                        # Filter by bbox size
                        if min_bbox_size is not None and w * h < min_bbox_size:
                            removed_count += 1
                            continue

                        filtered_lines.append(line)

                    # Check max bboxes per image
                    if max_bboxes_per_image and len(filtered_lines) > max_bboxes_per_image:
                        # Keep only first N bboxes
                        filtered_lines = filtered_lines[:max_bboxes_per_image]
                        removed_count += len(lines) - max_bboxes_per_image

                    # Rewrite file
                    with open(label_file, "w") as f:
                        f.writelines(filtered_lines)

                    # If no annotations left, remove image too
                    if not filtered_lines:
                        image_stem = label_file.stem
                        for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
                            img_file = images_dir / f"{image_stem}{ext}"
                            if img_file.exists():
                                img_file.unlink()
                                images_removed += 1
                                break

        # Run dedup if config provided
        if dedup_config and dedup_config.get('methods'):
            dedup_removed = self._dedup_pool(pool_name, dedup_config)
            images_removed += dedup_removed

        return {"annotations_removed": removed_count, "images_removed": images_removed}

    def _dedup_pool(self, pool_name: str, dedup_config: Dict[str, Any]) -> int:
        """Remove duplicate images using configured dedup methods"""
        from pipeline.dedup.unified import UnifiedDeduplicator

        pool_path = self._get_pool_path(pool_name)

        # Collect all images with their info - read from filtered/ directory
        images = []
        image_locations = {}  # Map image_name to (images_dir, labels_dir) for removal

        filtered_dir = pool_path / "filtered"
        if filtered_dir.exists():
            for dataset_subdir in filtered_dir.iterdir():
                if not dataset_subdir.is_dir():
                    continue
                images_dir = dataset_subdir / "images"
                labels_dir = dataset_subdir / "labels"
                if not images_dir.exists():
                    continue

                for img_path in images_dir.iterdir():
                    if img_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.bmp', '.gif']:
                        images.append({
                            "image_name": img_path.name,
                            "image_path": str(img_path),
                            "width": 0,
                            "height": 0,
                        })
                        image_locations[img_path.name] = (images_dir, labels_dir)

        if len(images) < 2:
            return 0

        # Use UnifiedDeduplicator to find duplicates
        deduplicator = UnifiedDeduplicator(dedup_config)
        to_remove = deduplicator.deduplicate(images)

        # Remove duplicate images
        removed_count = 0
        for img_name in to_remove:
            if img_name not in image_locations:
                continue
            images_dir, labels_dir = image_locations[img_name]
            img_file = images_dir / img_name
            if img_file.exists():
                img_file.unlink()
                # Also remove corresponding label file if exists
                label_file = (labels_dir / img_file.stem).with_suffix(".txt")
                if label_file.exists():
                    label_file.unlink()
                removed_count += 1

        return removed_count

    def delete_pool(self, pool_name: str) -> bool:
        """Delete a pool"""
        if pool_name not in self.metadata:
            return False

        pool_path = self._get_pool_path(pool_name)
        if pool_path.exists():
            shutil.rmtree(pool_path)

        del self.metadata[pool_name]
        self._save_metadata()
        return True

    def remove_dataset_from_pool(self, pool_name: str, dataset_name: str) -> bool:
        """Remove a dataset from a pool (both metadata and files)"""
        if pool_name not in self.metadata:
            return False

        pool_path = self._get_pool_path(pool_name)

        # Remove from metadata
        if dataset_name in self.metadata[pool_name].get("datasets", {}):
            del self.metadata[pool_name]["datasets"][dataset_name]

        # Remove from sources list if present
        if dataset_name in self.metadata[pool_name].get("sources", []):
            self.metadata[pool_name]["sources"].remove(dataset_name)

        self._save_metadata()

        # Remove dataset folder (images and labels) from filtered/
        dataset_dir = pool_path / "filtered" / dataset_name
        if dataset_dir.exists():
            shutil.rmtree(dataset_dir)

        return True

    def get_pool_image_count(self, pool_name: str) -> int:
        """Get total number of images in a pool"""
        pool_path = self._get_pool_path(pool_name)
        if not pool_path.exists():
            return 0

        total = 0

        # Read from filtered/ directory
        filtered_dir = pool_path / "filtered"
        if filtered_dir.exists():
            for dataset_subdir in filtered_dir.iterdir():
                if dataset_subdir.is_dir():
                    labels_dir = dataset_subdir / "labels"
                    if labels_dir.exists():
                        total += len(list(labels_dir.glob("*.txt")))

        return total

    def get_merged_image_count(self, pool_name: str, merged_name: str) -> int:
        """Get total number of images in a merged dataset"""
        merged_path = self.pools_dir / f"pool_{pool_name}" / "merged" / merged_name
        if not merged_path.exists():
            return 0

        total = 0
        for split in ["train", "val", "test"]:
            labels_dir = merged_path / "labels" / split
            if labels_dir.exists():
                total += len(list(labels_dir.glob("*.txt")))
        return total

    def get_merged_images(self, pool_name: str, merged_name: str, offset: int = 0, limit: int = 20) -> List[ImageAnnotation]:
        """Get paginated images from a merged dataset"""
        merged_path = self.pools_dir / f"pool_{pool_name}" / "merged" / merged_name
        if not merged_path.exists():
            return []

        all_label_files = []
        for split in ["train", "val", "test"]:
            labels_dir = merged_path / "labels" / split
            if labels_dir.exists():
                for label_file in labels_dir.glob("*.txt"):
                    all_label_files.append((split, label_file))

        all_label_files.sort(key=lambda x: (x[0], x[1].name))

        # Paginate
        total = len(all_label_files)
        paginated = all_label_files[offset:offset + limit]

        class_names = self.metadata.get(pool_name, {}).get("classes", [])
        result = []

        for split, label_file in paginated:
            stem = label_file.stem
            images_dir = merged_path / "images" / split

            image_path = None
            for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
                img_file = images_dir / f"{stem}{ext}"
                if img_file.exists():
                    image_path = img_file
                    break

            if image_path is None:
                continue

            try:
                from PIL import Image
                with Image.open(image_path) as img:
                    width, height = img.size
            except Exception:
                width, height = 0, 0

            bboxes = []
            with open(label_file) as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        class_id = int(parts[0])
                        cx, cy, w, h = map(float, parts[1:5])
                        class_name = class_names[class_id] if class_id < len(class_names) else str(class_id)
                        bboxes.append(BoundingBox(
                            class_id=class_id,
                            cx=cx,
                            cy=cy,
                            w=w,
                            h=h,
                            class_name=class_name
                        ))

            result.append(ImageAnnotation(
                image_name=image_path.name,
                image_path=str(image_path),
                width=width,
                height=height,
                bboxes=bboxes
            ))

        return result

    def get_pool_images(self, pool_name: str, offset: int = 0, limit: int = 20) -> List[ImageAnnotation]:
        """Get paginated images with annotations from a pool"""
        pool_path = self._get_pool_path(pool_name)
        if not pool_path.exists():
            return []

        # Collect all label files from filtered/ directory
        all_label_files = []
        filtered_dir = pool_path / "filtered"

        if filtered_dir.exists():
            for dataset_subdir in filtered_dir.iterdir():
                if dataset_subdir.is_dir():
                    labels_dir = dataset_subdir / "labels"
                    if labels_dir.exists():
                        for label_file in labels_dir.glob("*.txt"):
                            all_label_files.append((dataset_subdir.name, label_file))

        # Sort by dataset name then filename for consistent ordering
        all_label_files.sort(key=lambda x: (x[0], x[1].name))

        # Apply pagination
        total = len(all_label_files)
        paginated = all_label_files[offset:offset + limit]

        # Get class names from metadata
        class_names = self.metadata.get(pool_name, {}).get("classes", [])

        result = []
        for dataset_name, label_file in paginated:
            stem = label_file.stem

            # Read images from filtered/ directory
            images_dir = pool_path / "filtered" / dataset_name / "images"

            # Find image file
            image_path = None
            for ext in [".jpg", ".jpeg", ".png", ".bmp"]:
                img_file = images_dir / f"{stem}{ext}"
                if img_file.exists():
                    image_path = img_file
                    break

            if image_path is None:
                continue

            # Get image dimensions
            try:
                from PIL import Image
                with Image.open(image_path) as img:
                    width, height = img.size
            except Exception:
                width, height = 0, 0

            # Parse bboxes
            bboxes = []
            with open(label_file) as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        class_id = int(parts[0])
                        cx, cy, w, h = map(float, parts[1:5])
                        class_name = class_names[class_id] if class_id < len(class_names) else str(class_id)
                        bboxes.append(BoundingBox(
                            class_id=class_id,
                            cx=cx,
                            cy=cy,
                            w=w,
                            h=h,
                            class_name=class_name
                        ))

            result.append(ImageAnnotation(
                image_name=image_path.name,
                image_path=str(image_path),
                width=width,
                height=height,
                bboxes=bboxes
            ))

        return result


pool_manager = PoolManager()

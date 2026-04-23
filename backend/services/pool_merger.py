"""同池内数据集合并模块"""
import json
import random
import shutil
from pathlib import Path
from typing import Any, Dict, List
from datetime import datetime

import yaml

from pipeline.utils.fileio import ensure_dir, list_images
from pipeline.filter.quality_filter import detect_duplicates_phash_naive


PROJECT_ROOT = Path(__file__).parent.parent.parent


class PoolDatasetMerger:
    """同池内数据集合并器"""

    def __init__(self, pool_name: str, config: dict, logger=None):
        self.pool_name = pool_name
        # Resolve data_root relative to PROJECT_ROOT
        data_root = PROJECT_ROOT / config["data_root"]
        self.pool_path = data_root / f"pool_{pool_name}"
        self.filtered_dir = self.pool_path / "filtered"
        self.merged_dir = self.pool_path / "merged"
        self.logger = logger
        self.config = config

        # Load pool metadata to get class names
        self.pool_meta_file = data_root / "pools_metadata.json"
        self._classes = self._load_pool_classes()

    def _load_pool_classes(self) -> List[str]:
        """Load class names from pool metadata"""
        if self.pool_meta_file.exists():
            with open(self.pool_meta_file, encoding="utf-8") as f:
                metadata = json.load(f)
                pool_meta = metadata.get(self.pool_name, {})
                return pool_meta.get("classes", [])
        return []

    def _write_data_yaml(self, output_dir: Path, dataset_names: List[str], splits: dict):
        """Write data.yaml for YOLO training"""
        if not self._classes:
            self._log("警告: 无法获取类别信息，跳过生成 data.yaml")
            return

        data = {
            "path": str(output_dir.resolve()),
            "train": str((output_dir / "images" / "train").resolve()),
            "val": str((output_dir / "images" / "val").resolve()),
            "test": str((output_dir / "images" / "test").resolve()),
            "nc": len(self._classes),
            "names": {i: name for i, name in enumerate(self._classes)},
        }

        yaml_path = output_dir / "data.yaml"
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        self._log(f"已生成 data.yaml ({len(self._classes)} 个类别)")

    def _log(self, msg: str):
        if self.logger:
            self.logger.info(msg)
        print(f"[Merge] {msg}")

    def merge_datasets(
        self,
        dataset_names: List[str],
        merged_name: str,
        dedup: bool = True,
        dedup_config: Dict[str, Any] = None,
        train_ratio: float = 0.7,
        val_ratio: float = 0.2,
        test_ratio: float = 0.1,
        seed: int = 42,
    ) -> dict:
        """
        执行同池内数据集合并。
        """
        if len(dataset_names) < 2:
            raise ValueError("至少需要选择2个数据集进行合并")

        # 检查数据集是否存在
        for ds_name in dataset_names:
            ds_path = self.filtered_dir / ds_name
            if not ds_path.exists():
                raise FileNotFoundError(f"数据集不存在: {ds_name}")
            if not (ds_path / "images").exists() or not (ds_path / "labels").exists():
                raise ValueError(f"数据集格式错误，缺少 images 或 labels: {ds_name}")

        # 生成唯一的合并名称
        final_merged_name = self._get_unique_name(merged_name)
        output_dir = self.merged_dir / final_merged_name

        # 如果已存在，先删除
        if output_dir.exists():
            shutil.rmtree(output_dir)

        ensure_dir(output_dir)
        ensure_dir(output_dir / "images")
        ensure_dir(output_dir / "labels")

        # Step 1: 收集所有选中数据集的图片和标注
        self._log(f"收集数据集: {dataset_names}")
        all_samples = []
        for ds_name in dataset_names:
            ds_path = self.filtered_dir / ds_name
            images_dir = ds_path / "images"
            labels_dir = ds_path / "labels"

            for img_path in list_images(images_dir):
                label_path = labels_dir / (img_path.stem + ".txt")
                all_samples.append({
                    "image_path": img_path,
                    "label_path": label_path if label_path.exists() else None,
                    "source_dataset": ds_name,
                })

        total_images = len(all_samples)
        self._log(f"共收集 {total_images} 张图片")

        # Step 2: 去重（可选）
        duplicates_removed = 0
        if dedup and total_images > 0:
            if dedup_config and dedup_config.get('methods'):
                # 使用新的多方法去重
                self._log("开始多方法去重（交集策略）...")
                unique_samples, removed = self._multi_method_dedup(all_samples, dedup_config)
            else:
                # 兼容旧的 pHash 去重
                self._log("开始 pHash 去重...")
                unique_samples, removed = self._phash_dedup(all_samples)
            all_samples = unique_samples
            duplicates_removed = removed
            self._log(f"去重完成，移除 {duplicates_removed} 张重复图片，剩余 {len(all_samples)} 张")

        after_dedup = len(all_samples)

        # Step 3: 重新划分 train/val/test
        self._log("重新划分数据集...")
        random.seed(seed)
        random.shuffle(all_samples)

        total = len(all_samples)
        train_end = int(total * train_ratio)
        val_end = train_end + int(total * val_ratio)

        train_samples = all_samples[:train_end]
        val_samples = all_samples[train_end:val_end]
        test_samples = all_samples[val_end:]

        splits = {
            "train": train_samples,
            "val": val_samples,
            "test": test_samples,
        }

        # Step 4: 复制到输出目录
        self._log("复制文件到输出目录...")
        copied_count = 0
        for split_name, samples in splits.items():
            split_img_dir = output_dir / "images" / split_name
            split_lbl_dir = output_dir / "labels" / split_name
            ensure_dir(split_img_dir)
            ensure_dir(split_lbl_dir)

            for i, sample in enumerate(samples):
                # 使用数据集名_序号 避免冲突
                new_name = f"{sample['source_dataset']}_{i:06d}{sample['image_path'].suffix}"
                dst_img = split_img_dir / new_name

                if not dst_img.exists():
                    shutil.copy2(sample["image_path"], dst_img)

                if sample["label_path"] and sample["label_path"].exists():
                    dst_lbl = split_lbl_dir / (dst_img.stem + ".txt")
                    shutil.copy2(sample["label_path"], dst_lbl)

                copied_count += 1

        # Step 5: 写入合并信息
        merged_info = {
            "name": final_merged_name,
            "created_at": datetime.utcnow().isoformat(),
            "source_datasets": dataset_names,
            "total_images": total_images,
            "after_dedup": after_dedup,
            "duplicates_removed": duplicates_removed,
            "splits": {
                "train": len(train_samples),
                "val": len(val_samples),
                "test": len(test_samples),
            },
            "dedup_enabled": dedup,
            "phash_threshold": 10,
            "ratios": {
                "train": train_ratio,
                "val": val_ratio,
                "test": test_ratio,
            }
        }

        with open(output_dir / "merged_info.json", "w", encoding="utf-8") as f:
            json.dump(merged_info, f, indent=2, ensure_ascii=False)

        # Step 6: 写入 data.yaml (YOLO标准配置)
        self._write_data_yaml(output_dir, dataset_names, splits)

        self._log(f"合并完成: {final_merged_name}")

        return {
            "merged_name": final_merged_name,
            "output_path": str(output_dir),
            "total_images": total_images,
            "after_dedup": after_dedup,
            "duplicates_removed": duplicates_removed,
            "train": len(train_samples),
            "val": len(val_samples),
            "test": len(test_samples),
        }

    def _phash_dedup(self, samples: List[dict], threshold: int = 10) -> tuple:
        """
        使用 pHash 进行去重。
        复用 pipeline.filter.quality_filter.detect_duplicates_phash_naive
        """
        # 检查 imagehash 是否可用
        try:
            import imagehash
            import PIL
        except ImportError as e:
            self._log(f"警告: imagehash/PIL 导入失败 ({e})，无法进行 pHash 去重")
            return samples, 0

        # 构建 image_paths 列表 (每个元素需要包含 image_path 和 phash)
        image_paths_with_hash = []
        for sample in samples:
            try:
                # 计算 pHash
                from PIL import Image
                img = Image.open(sample["image_path"])
                phash = str(imagehash.phash(img))
                image_paths_with_hash.append({
                    "image_path": sample["image_path"],
                    "phash": phash,
                })
            except Exception as e:
                # 无法计算 pHash 的图片保留
                image_paths_with_hash.append({
                    "image_path": sample["image_path"],
                    "phash": None,
                })

        # 使用现有的去重函数
        dup_map = detect_duplicates_phash_naive(
            image_paths_with_hash,
            hamming_threshold=threshold,
            num_workers=4,
        )

        # 找出要保留的图片（不在 dup_map 的 key 中的）
        dup_paths = set(dup_map.keys())
        unique_samples = [s for s in samples if str(s["image_path"]) not in dup_paths]

        return unique_samples, len(dup_paths)

    def _multi_method_dedup(self, samples: List[dict], dedup_config: Dict) -> tuple:
        """使用多种方法进行去重（交集策略）"""
        from backend.pipeline.dedup.unified import UnifiedDeduplicator

        # 转换为统一格式
        images = [{'image_path': s['image_path']} for s in samples]

        deduplicator = UnifiedDeduplicator(dedup_config)
        to_remove = set(deduplicator.deduplicate(images))

        unique_samples = [s for s in samples if str(s['image_path']) not in to_remove]
        return unique_samples, len(to_remove)

    def _get_unique_name(self, base_name: str) -> str:
        """生成唯一的合并名称"""
        if not self.merged_dir.exists():
            return base_name

        existing = [d.name for d in self.merged_dir.iterdir() if d.is_dir()]
        if base_name not in existing:
            return base_name

        # 追加序号
        counter = 1
        while f"{base_name}_{counter}" in existing:
            counter += 1
        return f"{base_name}_{counter}"

    def get_merged_list(self) -> List[dict]:
        """获取已合并的数据集列表"""
        if not self.merged_dir.exists():
            return []

        result = []
        for merged_dir_item in self.merged_dir.iterdir():
            if not merged_dir_item.is_dir():
                continue

            info_file = merged_dir_item / "merged_info.json"
            if info_file.exists():
                with open(info_file, encoding="utf-8") as f:
                    info = json.load(f)
                    result.append(info)
            else:
                # 旧格式，手动统计
                img_count = sum(
                    len(list((merged_dir_item / "images" / split).glob("*")))
                    for split in ["train", "val", "test"]
                    if (merged_dir_item / "images" / split).exists()
                )
                result.append({
                    "name": merged_dir_item.name,
                    "created_at": datetime.fromtimestamp(merged_dir_item.stat().st_mtime).isoformat(),
                    "total_images": img_count,
                    "splits": {"train": 0, "val": 0, "test": 0},
                })

        return result

    def delete_merged(self, merged_name: str) -> bool:
        """删除指定的合并数据集"""
        merged_path = self.merged_dir / merged_name
        if not merged_path.exists():
            return False

        shutil.rmtree(merged_path)
        return True

"""
质量过滤模块 - Phase 2
过滤维度：分辨率、模糊度、亮度、重复（pHash）
支持多进程、仅标记模式、filter_report.csv
优化：图片只读一次，FAISS加速去重，并行处理数据集
"""
import csv
import os
from concurrent.futures import ProcessPoolExecutor, as_completed, ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from tqdm import tqdm

from pipeline.utils.models import FilterResult
from pipeline.utils.fileio import ensure_dir, list_images
from pipeline.utils.config import get_num_workers


# ─── 单图过滤 + pHash计算（一次读取，多个指标）───────────────────────────────

def _filter_single_with_phash(args: tuple) -> dict:
    """多进程工作函数：对单张图片执行质量检查并计算pHash（一次读取）"""
    img_path_str, cfg_filter, compute_phash_flag = args
    result = {
        "image_path": img_path_str,
        "passed": True,
        "reasons": [],
        "metrics": {},
        "phash": None,
    }
    try:
        img = cv2.imread(img_path_str)
        if img is None:
            result["passed"] = False
            result["reasons"].append("cannot_read")
            return result

        h, w = img.shape[:2]
        result["metrics"]["width"] = w
        result["metrics"]["height"] = h

        # 1. 分辨率检查
        min_w = cfg_filter.get("min_width", 320)
        min_h = cfg_filter.get("min_height", 320)
        if w < min_w or h < min_h:
            result["passed"] = False
            result["reasons"].append(f"low_resolution({w}x{h})")

        # 2. 模糊检查（Laplacian方差）
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        result["metrics"]["blur_score"] = round(blur_score, 2)
        blur_thresh = cfg_filter.get("blur_threshold", 100)
        if blur_score < blur_thresh:
            result["passed"] = False
            result["reasons"].append(f"blurry({blur_score:.1f}<{blur_thresh})")

        # 3. 亮度检查
        brightness = float(gray.mean())
        result["metrics"]["brightness"] = round(brightness, 2)
        bmin = cfg_filter.get("brightness_min", 30)
        bmax = cfg_filter.get("brightness_max", 220)
        if brightness < bmin:
            result["passed"] = False
            result["reasons"].append(f"too_dark({brightness:.1f}<{bmin})")
        elif brightness > bmax:
            result["passed"] = False
            result["reasons"].append(f"overexposed({brightness:.1f}>{bmax})")

        # 4. pHash计算（只对通过的图片）
        if compute_phash_flag and result["passed"]:
            try:
                import imagehash
                from PIL import Image
                pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                result["phash"] = str(imagehash.phash(pil_img))
            except Exception:
                pass  # pHash计算失败不影响passed状态

    except Exception as e:
        result["passed"] = False
        result["reasons"].append(f"error:{e}")

    return result


# ─── pHash重复检测（FAISS加速 O(N log N)）──────────────────────────────────

def _hex_to_binary_array(hex_str: str) -> np.ndarray:
    """将16进制pHash字符串转换为二进制数组"""
    # pHash通常是64位 (16字符16进制)
    arr = np.zeros(64, dtype=np.float32)
    for i, c in enumerate(hex_str):
        val = int(c, 16)
        for bit in range(4):
            arr[i * 4 + bit] = (val >> (3 - bit)) & 1
    return arr


def detect_duplicates_phash_faiss(
    image_paths: List[Path],
    hamming_threshold: int = 10,
    num_workers: int = 4,
) -> Dict[str, str]:
    """
    使用FAISS加速的pHash去重，O(N log N)复杂度。
    返回 {重复图片路径: 保留图片路径}
    """
    try:
        import faiss
    except ImportError:
        # fallback到朴素实现
        return detect_duplicates_phash_naive(image_paths, hamming_threshold, num_workers)

    # 提取有效phash的数据
    phash_data: List[Tuple[str, str]] = []  # (path, hex_hash)
    for r in image_paths:
        if r.get("phash"):
            phash_data.append((str(r["image_path"]), r["phash"]))

    if len(phash_data) < 2:
        return {}

    # 转换为二进制向量
    vectors = np.vstack([_hex_to_binary_array(h) for _, h in phash_data]).astype("float32")

    # 使用汉明距离需要用 binary codec
    d = vectors.shape[1]  # 64维
    quantizer = faiss.IndexBinaryFlat(d)
    index = faiss.IndexBinaryIVF(quantizer, d, 256)
    index.nprobe = 32
    index.add(vectors)

    duplicates: Dict[str, str] = {}
    removed_paths: set = set()

    # 搜索时使用hamming_radius
    hamming_radius = hamming_threshold // 4  # 转换，因为FAISS用字节级别

    for i, (path, hex_hash) in enumerate(tqdm(phash_data, desc="FAISS去重")):
        if path in removed_paths:
            continue

        query_vec = _hex_to_binary_array(hex_hash).reshape(1, -1)
        distances, indices = index.search(query_vec, k=min(20, len(phash_data)))

        for j, (dist, idx) in enumerate(zip(distances[0], indices[0])):
            if idx < 0 or idx == i:
                continue
            neighbor_path = phash_data[idx][0]
            if neighbor_path in removed_paths:
                continue
            # FAISS返回的是字节级别的距离，需要转换
            actual_hamming = dist * 4  # 近似转换
            if actual_hamming <= hamming_threshold:
                duplicates[neighbor_path] = path
                removed_paths.add(neighbor_path)

    return duplicates


def detect_duplicates_phash_naive(
    image_paths: List[Path],
    hamming_threshold: int = 10,
    num_workers: int = 4,
) -> Dict[str, str]:
    """朴素pHash去重（O(N²)，作为FAISS不可用时的fallback）"""
    # 从结果中提取phash
    phash_list = [(str(r["image_path"]), r.get("phash")) for r in image_paths if r.get("phash")]
    if len(phash_list) < 2:
        return {}

    hash_map = {p: h for p, h in phash_list if h}

    def hamming(h1: str, h2: str) -> int:
        return bin(int(h1, 16) ^ int(h2, 16)).count("1")

    duplicates: Dict[str, str] = {}
    representatives: List[Tuple[str, str]] = []

    for path in tqdm(hash_map.keys(), desc="朴素去重"):
        h = hash_map[path]
        found = False
        for rep_path, rep_hash in representatives:
            if hamming(h, rep_hash) <= hamming_threshold:
                duplicates[path] = rep_path
                found = True
                break
        if not found:
            representatives.append((path, h))

    return duplicates


def _compute_phash_only(args: tuple) -> tuple:
    """独立计算pHash的工作函数（用于未在过滤时计算的情况）"""
    img_path_str, = args
    try:
        import imagehash
        from PIL import Image
        img = Image.open(img_path_str).convert("RGB")
        return img_path_str, str(imagehash.phash(img))
    except Exception:
        return img_path_str, None


# ─── 主过滤器 ────────────────────────────────────────────────────────────────

class QualityFilter:
    """
    质量过滤主类。
    输入：pool/unified/，输出：pool/filtered/
    支持多进程、仅标记模式、filter_report.csv
    优化：图片只读一次，FAISS加速去重，并行处理数据集
    """

    def __init__(self, pool_root: Path, config: dict, logger=None):
        self.pool_root = pool_root
        self.unified_dir = pool_root / "unified"
        self.filtered_dir = pool_root / "filtered"
        self.config = config
        self.filter_cfg = config.get("filter", {})
        self.dedup_cfg = config.get("dedup", {})
        self.logger = logger
        self.num_workers = get_num_workers(config)

    def filter_dataset(self, dataset_name: str, progress_callback: Optional[callable] = None) -> List[FilterResult]:
        """过滤单个数据集"""
        unified_ds = self.unified_dir / dataset_name
        # Look for images in various possible locations
        # Priority: images/, <split>/images/, or direct
        if (unified_ds / "images").exists():
            images = list_images(unified_ds / "images")
        else:
            # Check for split subdirectories (e.g., train/, val/, test/)
            split_dirs = [d for d in unified_ds.iterdir() if d.is_dir() and d.name in ("train", "val", "test")]
            if split_dirs:
                images = list_images(split_dirs[0] / "images") if (split_dirs[0] / "images").exists() else []
            else:
                images = list_images(unified_ds)

        if not images:
            return []

        cfg_filter = self.filter_cfg
        # 图片只需读取一次：同时做质量检查和pHash计算
        tasks = [(str(p), cfg_filter, True) for p in images]
        total_tasks = len(tasks)

        # Phase 1: Quality filtering with progress
        if progress_callback:
            progress_callback(0, total_tasks, "filter_quality")
        raw_results: List[dict] = []
        with ProcessPoolExecutor(max_workers=self.num_workers) as executor:
            futures = {executor.submit(_filter_single_with_phash, t): t for t in tasks}
            for i, future in enumerate(as_completed(futures)):
                raw_results.append(future.result())
                if progress_callback:
                    progress_callback(i + 1, total_tasks, "filter_quality")

        # Phase 2: pHash dedup with progress
        passed_results = [r for r in raw_results if r["passed"] and r.get("phash")]
        dup_map = {}
        total_dedup = len(passed_results)
        if progress_callback:
            progress_callback(0, total_dedup, "filter_dedup")
        if len(passed_results) > 1:
            try:
                dup_map = detect_duplicates_phash_faiss(
                    passed_results,
                    hamming_threshold=self.dedup_cfg.get("phash_hamming_threshold", 10),
                    num_workers=self.num_workers,
                )
            except Exception as e:
                if self.logger:
                    self.logger.warning(f"FAISS去重失败，回退到朴素实现: {e}")
                dup_map = detect_duplicates_phash_naive(
                    passed_results,
                    hamming_threshold=self.dedup_cfg.get("phash_hamming_threshold", 10),
                    num_workers=self.num_workers,
                )
            if progress_callback:
                progress_callback(total_dedup, total_dedup, "filter_dedup")

        # 对有phash但未被去重的图片，如果pHash计算失败，需要补充计算
        passed_without_phash = [r for r in raw_results if r["passed"] and not r.get("phash")]
        if passed_without_phash and len(passed_without_phash) > 1:
            # 补充计算pHash
            paths_to_hash = [r["image_path"] for r in passed_without_phash]
            extra_dups = self._compute_extra_phash(
                paths_to_hash,
                hamming_threshold=self.dedup_cfg.get("phash_hamming_threshold", 10),
            )
            # 合并去重结果（优先保留已有映射）
            for dup, rep in extra_dups.items():
                if dup not in dup_map:
                    dup_map[dup] = rep

        # 构建最终结果
        results: List[FilterResult] = []
        for r in raw_results:
            path = r["image_path"]
            passed = r["passed"]
            reasons = list(r["reasons"])
            if passed and path in dup_map:
                passed = False
                reasons.append(f"duplicate_of:{dup_map[path]}")
            results.append(FilterResult(
                image_path=Path(path),
                passed=passed,
                reasons=reasons,
                metrics=r["metrics"],
            ))

        # 输出文件/标记
        mark_only = self.filter_cfg.get("mark_only", False)
        out_ds = self.filtered_dir / dataset_name
        ensure_dir(out_ds)

        # Clear existing filtered images/labels before copying new results
        import shutil
        images_dir = out_ds / "images"
        labels_dir = out_ds / "labels"
        if images_dir.exists():
            shutil.rmtree(images_dir)
        if labels_dir.exists():
            shutil.rmtree(labels_dir)
        ensure_dir(images_dir)
        ensure_dir(labels_dir)

        # Phase 3: Copy files with progress
        if progress_callback:
            progress_callback(0, len(results), "filter_copy")
        self._copy_results_parallel(results, dataset_name, out_ds, mark_only, progress_callback)

        self._write_report(results, dataset_name)
        return results

    def _compute_extra_phash(
        self,
        image_paths: List[str],
        hamming_threshold: int = 10,
    ) -> Dict[str, str]:
        """为缺少pHash的图片补充计算（串行，因为已经错过了并行机会）"""
        hash_map: Dict[str, str] = {}
        for path_str in tqdm(image_paths, desc="补充计算pHash"):
            _, phash = _compute_phash_only((path_str,))
            if phash:
                hash_map[path_str] = phash

        if len(hash_map) < 2:
            return {}

        # 使用朴素实现（数量少，O(N²)可接受）
        def hamming(h1: str, h2: str) -> int:
            return bin(int(h1, 16) ^ int(h2, 16)).count("1")

        duplicates: Dict[str, str] = {}
        representatives: List[Tuple[str, str]] = []

        for path in hash_map.keys():
            h = hash_map[path]
            found = False
            for rep_path, rep_hash in representatives:
                if hamming(h, rep_hash) <= hamming_threshold:
                    duplicates[path] = rep_path
                    found = True
                    break
            if not found:
                representatives.append((path, h))

        return duplicates

    def _copy_results_parallel(
        self,
        results: List[FilterResult],
        dataset_name: str,
        out_ds: Path,
        mark_only: bool,
        progress_callback: Optional[callable] = None,
    ):
        """并行复制过滤后的文件"""
        from pipeline.utils.fileio import safe_copy

        def _find_label_path(img_path: Path) -> Optional[Path]:
            """从图片路径推断label路径，支持多种目录结构"""
            # Method 1: Replace /images/ with /labels/ and change extension to .txt
            label_path = Path(str(img_path).replace("/images/", "/labels/")).with_suffix(".txt")
            if label_path.exists():
                return label_path
            # Method 2: Try sibling .txt file in same directory as image
            txt_path = img_path.with_suffix(".txt")
            if txt_path.exists():
                return txt_path
            return None

        def copy_one(res: FilterResult):
            if res.passed:
                img_dst = out_ds / "images" / res.image_path.name
                if res.image_path.exists():
                    safe_copy(res.image_path, img_dst)
                # 动态查找label路径（不再硬编码train）
                label_src = _find_label_path(res.image_path)
                if label_src:
                    label_dst = out_ds / "labels" / (res.image_path.stem + ".txt")
                    safe_copy(label_src, label_dst)
            elif mark_only:
                img_dst = out_ds / "images" / res.image_path.name
                if res.image_path.exists():
                    safe_copy(res.image_path, img_dst)
                flag = out_ds / "flagged" / (res.image_path.stem + ".flag")
                ensure_dir(flag.parent)
                flag.write_text(";".join(res.reasons))

        # 使用线程池并行IO，带进度回调
        total = len(results)
        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            futures = {executor.submit(copy_one, res): res for res in results}
            for i, future in enumerate(as_completed(futures)):
                future.result()
                if progress_callback:
                    progress_callback(i + 1, total, "filter_copy")

    def _copy_filtered(self, img_path: Path, dataset_name: str, out_dir: Path):
        """将通过的图片及其标注复制到filtered目录"""
        from pipeline.utils.fileio import safe_copy
        # 复制图片
        img_dst = out_dir / "images" / img_path.name
        if img_path.exists():
            safe_copy(img_path, img_dst)
        # 动态查找label路径（支持多种目录结构）
        # Method 1: Replace /images/ with /labels/ and change extension to .txt
        label_path = Path(str(img_path).replace("/images/", "/labels/")).with_suffix(".txt")
        if not label_path.exists():
            # Method 2: Try sibling .txt file
            label_path = img_path.with_suffix(".txt")
        if label_path.exists():
            label_dst = out_dir / "labels" / img_path.with_suffix(".txt").name
            safe_copy(label_path, label_dst)

    def _write_report(self, results: List[FilterResult], dataset_name: str):
        """写 filter_report.csv"""
        report_path = self.filtered_dir / dataset_name / "filter_report.csv"
        ensure_dir(report_path.parent)
        with open(report_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["image_path", "passed", "filter_reason", "width",
                             "height", "blur_score", "brightness"])
            for r in results:
                m = r.metrics
                writer.writerow([
                    str(r.image_path),
                    r.passed,
                    "|".join(r.reasons),
                    m.get("width", ""),
                    m.get("height", ""),
                    m.get("blur_score", ""),
                    m.get("brightness", ""),
                ])

    def filter_all(self) -> Dict[str, List[FilterResult]]:
        """过滤unified/下所有数据集（并行处理）"""
        if not self.unified_dir.exists():
            raise FileNotFoundError(f"unified/ 不存在: {self.unified_dir}")

        dataset_names = [ds.name for ds in sorted(self.unified_dir.iterdir()) if ds.is_dir()]
        if not dataset_names:
            return {}

        # 并行处理所有数据集
        all_results: Dict[str, List[FilterResult]] = {}

        with ThreadPoolExecutor(max_workers=min(len(dataset_names), self.num_workers)) as executor:
            futures = {
                executor.submit(self.filter_dataset, name): name
                for name in dataset_names
            }

            for future in as_completed(futures):
                name = futures[future]
                try:
                    results = future.result()
                    all_results[name] = results
                    if self.logger:
                        passed = sum(1 for r in results if r.passed)
                        self.logger.info(f"过滤 {name}: {passed}/{len(results)} 通过")
                except Exception as e:
                    if self.logger:
                        self.logger.warning(f"数据集 {name} 过滤失败: {e}")

        return all_results

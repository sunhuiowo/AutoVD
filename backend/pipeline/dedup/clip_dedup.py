"""
CLIP Embedding 近似重复检测（可选，需GPU）
使用 FAISS 向量检索加速
"""
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np

# 全局模型缓存（进程内只加载一次）
_CLIP_MODEL_CACHE: Dict[str, tuple] = {}


def _get_clip_model_and_processor(device: str = "cuda"):
    """获取缓存的 CLIP 模型和 processor（进程内单例）"""
    cache_key = f"openai/clip-vit-base-patch32:{device}"
    if cache_key not in _CLIP_MODEL_CACHE:
        try:
            import torch
            from transformers import CLIPProcessor, CLIPModel
            model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(device)
            processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            model.eval()
            _CLIP_MODEL_CACHE[cache_key] = (model, processor)
        except ImportError:
            return None, None
    return _CLIP_MODEL_CACHE[cache_key]


def compute_clip_embeddings(
    image_paths: List[Path],
    batch_size: int = 64,
    device: str = "cuda",
) -> Optional[np.ndarray]:
    """
    计算图片的CLIP embeddings。
    返回 (N, D) float32 numpy数组，失败返回None。
    使用进程内单例缓存避免重复加载模型。
    """
    model, processor = _get_clip_model_and_processor(device)
    if model is None:
        return None

    import torch
    from PIL import Image

    all_embeddings = []
    for i in range(0, len(image_paths), batch_size):
        batch_paths = image_paths[i:i + batch_size]
        images = []
        for p in batch_paths:
            try:
                images.append(Image.open(p).convert("RGB"))
            except Exception:
                images.append(Image.new("RGB", (224, 224)))

        inputs = processor(images=images, return_tensors="pt", padding=True).to(device)
        with torch.no_grad():
            feats = model.get_image_features(**inputs)
            feats = feats / feats.norm(dim=-1, keepdim=True)
        all_embeddings.append(feats.cpu().numpy())

    return np.vstack(all_embeddings).astype("float32")


def detect_duplicates_clip(
    image_paths: List[Path],
    cosine_threshold: float = 0.95,
    batch_size: int = 64,
    faiss_batch_size: int = 10000,
) -> Dict[str, str]:
    """
    使用CLIP+FAISS检测近似重复图片。
    返回 {重复图片路径: 保留图片路径}
    """
    try:
        import faiss
    except ImportError:
        return {}

    embeddings = compute_clip_embeddings(image_paths, batch_size=batch_size)
    if embeddings is None or len(embeddings) == 0:
        return {}

    n, d = embeddings.shape
    index = faiss.IndexFlatIP(d)  # 内积 = 余弦相似度（已归一化）
    index.add(embeddings)

    duplicates: Dict[str, str] = {}
    removed: set = set()

    for i in range(0, n, faiss_batch_size):
        batch = embeddings[i:i + faiss_batch_size]
        distances, indices = index.search(batch, k=2)  # k=2：自身+最近邻

        for j, (dists, idxs) in enumerate(zip(distances, indices)):
            global_i = i + j
            if str(image_paths[global_i]) in removed:
                continue
            # dists[0]是自身（余弦=1.0），dists[1]是最近邻
            if len(dists) > 1 and dists[1] >= cosine_threshold:
                neighbor_idx = idxs[1]
                if neighbor_idx != global_i and str(image_paths[neighbor_idx]) not in removed:
                    dup_path = str(image_paths[global_i])
                    keep_path = str(image_paths[neighbor_idx])
                    duplicates[dup_path] = keep_path
                    removed.add(dup_path)

    return duplicates

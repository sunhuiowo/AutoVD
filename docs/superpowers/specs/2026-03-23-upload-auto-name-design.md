# 上传数据自动识别名称设计

## 概述

在数据集上传时，自动从文件名提取名称填入表单，检测重复名称时自动追加序号，并在类别池中按数据集分离存储。

## 需求

1. **自动识别名称**：上传 ZIP 文件时，从文件名自动提取数据集名称（如 `dataset_v1.zip` → `dataset_v1`）
2. **重复处理**：检测到名称重复时，自动追加序号（`_1`, `_2`）而非弹窗打断
3. **数据集隔离**：同一类别池中，不同来源数据集存放在独立子文件夹
4. **灵活性**：支持用户修改自动填入的名称

## 架构设计

### 存储结构变更

**现有结构（扁平）**：
```
backend/data/pools/pool_{pool_name}/
├── images/          # 所有图片打平
├── labels/          # 所有标签打平
```

**新结构（隔离）**：
```
backend/data/pools/pool_{pool_name}/
├── datasets/
│   ├── {dataset_a}/
│   │   ├── images/
│   │   └── labels/
│   └── {dataset_b}/
│       ├── images/
│       └── labels/
```

### metadata.json 结构变更

**现有结构**：
```json
{
  "car-dog-person": {
    "classes": ["car", "dog", "person"],
    "created_at": "2026-03-20T17:34:07.914905",
    "sources": ["yolo_test", "coco_ds"]
  }
}
```

**新结构（向后兼容）**：
```json
{
  "car-dog-person": {
    "classes": ["car", "dog", "person"],
    "created_at": "2026-03-20T17:34:07.914905",
    "sources": ["yolo_test", "coco_ds"],
    "datasets": {
      "yolo_test": {
        "added_at": "2026-03-23T10:00:00",
        "image_count": 100
      },
      "coco_ds": {
        "added_at": "2026-03-23T11:00:00",
        "image_count": 200
      }
    }
  }
}
```

**兼容性处理**：
- 读取时：若无 `datasets` 字段，将 `sources` 数组转换为 `datasets` 对象（虚拟数据）
- 写入时：始终使用新结构

## API 设计

### 1. `POST /api/datasets/upload`

现有端点，前端修改参数名以保持一致：

**Request (multipart/form-data):**
```
name: string        # 数据集名称（前端自动生成+可修改）
source_format: string  # 原始格式（coco/voc/yolo/labelme）
file: File         # ZIP 文件
```

**Response:**
```json
{
  "id": "uuid",
  "name": "dataset_v1",
  "source_format": "coco",
  "raw_path": "/path/to/uploads/dataset_v1",
  "detected_classes": ["car", "person"],
  "pool_name": "car-person",
  "image_count": 100,
  "status": "raw"
}
```

### 2. `GET /api/datasets/check-name`

新增端点，用于前端检测名称是否重复：

**Request:** `GET /api/datasets/check-name?name={name}`

**Response:**
```json
{
  "available": false,
  "suggested": "dataset_v1_1",
  "original": "dataset_v1"
}
```

**逻辑**：
- 检查数据库中是否已存在同名 dataset
- 若已存在，生成 `name_1`, `name_2` 等序号直到找到可用名称
- 返回 `available: true` 表示可用，`available: false` 表示已被占用

### 3. `POST /api/convert`

现有端点，需修改以支持新的存储结构：

- 将过滤后的数据复制到 `pool_{pool_name}/datasets/{dataset_name}/` 子目录
- 更新 `pools_metadata.json` 的 `datasets` 字段

## 后端改动

### 1. `backend/api/datasets.py`

**新增端点：**
- `GET /datasets/check-name` - 检查名称重复

**修改端点：**
- `POST /datasets/upload` - 无需改动参数处理逻辑，仅前端需要自动填入名称

### 2. `backend/routers/convert.py`

**修改 `_run_pipeline_for_dataset` 函数**：
- 将过滤后的数据复制到 `pool_{pool_name}/datasets/{dataset_name}/images/` 和 `labels/`
- 更新 `pool_manager.metadata` 的 `datasets` 字段

### 3. `backend/services/pool_manager.py`

**修改 `add_to_pool` 方法**：
- 支持 `dataset_name` 参数
- 创建 `datasets/{dataset_name}/images/` 和 `datasets/{dataset_name}/labels/` 子目录

**修改 `_get_pool_stats` 方法**：
- 统计 `datasets` 目录下的所有子目录数量和总图片数

## 前端改动

### `frontend/src/pages/DatasetList.tsx`

**修改 `UploadForm` 组件**：

1. **文件选择事件处理**（`onChange`）：
```tsx
const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
  const file = e.target.files?.[0];
  if (file) {
    // 从文件名提取名称（去掉扩展名 .zip）
    const autoName = file.name.replace(/\.zip$/i, '');
    setName(autoName);
  }
};
```

2. **名称重复检测**（在 `onChange` 后调用）：
```tsx
const checkAndSuggestName = async (name: string) => {
  const res = await api.checkDatasetName(name);
  if (!res.data.available) {
    setName(res.data.suggested);
  }
};
```

3. **交互流程**：
- 用户点击上传 → 选择文件 → 文件名自动填入 → 检测重复 → 自动修改为 `dataset_1` → 用户可继续编辑 → 提交

## 数据迁移策略

### 现有数据迁移脚本

```python
# scripts/migrate_pool_structure.py
def migrate_pool(pool_name: str):
    """将现有池从扁平结构迁移到子文件夹结构"""
    pool_path = Path(f"backend/data/pools/pool_{pool_name}")

    # 创建 datasets 目录
    datasets_dir = pool_path / "datasets" / "__legacy__"
    datasets_dir.mkdir(parents=True, exist_ok=True)

    # 移动现有文件
    (pool_path / "images").rename(datasets_dir / "images")
    (pool_path / "labels").rename(datasets_dir / "labels")

    # 更新 metadata
    # sources 数组 → datasets 对象
```

### 兼容性处理

1. **读取时**：检查是否有 `datasets` 字段，无则虚拟构造
2. **写入时**：始终写入新结构
3. **迁移**：提供一次性迁移脚本，不强制迁移现有数据

## 实现步骤

| 步骤 | 内容 | 优先级 |
|------|------|--------|
| 1 | 后端新增 `GET /datasets/check-name` API | P0 |
| 2 | 前端 `UploadForm` 添加文件选择自动填入 | P0 |
| 3 | 前端添加名称重复检测调用 | P0 |
| 4 | 后端修改 `convert.py` 支持子文件夹结构 | P0 |
| 5 | 后端修改 `pool_manager.py` 支持子文件夹 | P0 |
| 6 | 添加数据迁移脚本 | P1 |
| 7 | 手动测试完整流程 | P1 |
| 8 | 更新 metadata 兼容性处理逻辑 | P1 |

## 错误处理

| 场景 | 处理方式 |
|------|----------|
| 上传文件名为空 | 使用 "untitled" + 时间戳 |
| 磁盘空间不足 | 返回 507 错误，前端提示 |
| 文件权限错误 | 返回 403 错误，前端提示 |
| 数据集名称冲突 | 自动追加序号 |

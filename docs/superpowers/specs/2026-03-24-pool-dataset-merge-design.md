# 同池数据集合并功能设计

## 概述

在类别池中，选择同池内的多个数据集，合并为一个统一数据集，支持重新划分和 pHash 去重。

## 需求

1. **同池合并**：只能合并同一池内的数据集
2. **灵活选择**：用户选择要合并的数据集（多选）
3. **文件处理**：复制原始文件到临时目录处理，原始数据不变
4. **重新拆分**：合并后按比例重新随机划分 train/val/test
5. **去重**：合并时运行 pHash 去重
6. **结果存储**：输出到池内 `merged/` 目录

## 存储结构

```
backend/data_pool/pool_hat-person/
├── datasets/
│   ├── VOC2028/images/, labels/
│   └── VOC2028_1/images/, labels/
└── merged/                          # 合并输出
    ├── images/
    │   ├── train/
    │   ├── val/
    │   └── test/
    ├── labels/
    │   ├── train/
    │   ├── val/
    │   └── test/
    └── merged_info.json             # 合并元信息
```

## API 设计

### `POST /api/pools/{pool_name}/merge-datasets`

合并同池内的多个数据集。

**Request:**
```json
{
  "dataset_names": ["VOC2028", "VOC2028_1"],
  "merged_name": "hat-person-merged",
  "dedup": true,
  "train_ratio": 0.7,
  "val_ratio": 0.2,
  "test_ratio": 0.1
}
```

**Response:**
```json
{
  "merged_name": "hat-person-merged",
  "output_path": "backend/data_pool/pool_hat-person/merged",
  "total_images": 4704,
  "after_dedup": 4500,
  "duplicates_removed": 204,
  "train": 3150,
  "val": 900,
  "test": 450
}
```

### `GET /api/pools/{pool_name}/merged`

获取池内已合并的数据集列表。

**Response:**
```json
{
  "items": [
    {
      "name": "hat-person-merged",
      "created_at": "2026-03-24T10:00:00",
      "total_images": 4500,
      "train": 3150,
      "val": 900,
      "test": 450
    }
  ]
}
```

### `DELETE /api/pools/{pool_name}/merged/{merged_name}`

删除指定的合并数据集。

## 后端改动

### 1. `backend/routers/pools.py`

新增端点：
- `POST /pools/{pool_name}/merge-datasets` - 执行合并
- `GET /pools/{pool_name}/merged` - 获取合并列表
- `DELETE /pools/{pool_name}/merged/{merged_name}` - 删除合并

### 2. `backend/services/pool_merger.py` (新增)

同池合并服务：

```python
class PoolDatasetMerger:
    """同池内数据集合并器"""

    def __init__(self, pool_name: str, config: dict, logger=None):
        self.pool_name = pool_name
        self.pool_path = Path(config["data_root"]) / f"pool_{pool_name}"
        self.datasets_dir = self.pool_path / "datasets"
        self.merged_dir = self.pool_path / "merged"

    def merge_datasets(
        self,
        dataset_names: List[str],
        merged_name: str,
        dedup: bool = True,
        train_ratio: float = 0.7,
        val_ratio: float = 0.2,
        test_ratio: float = 0.1,
    ) -> dict:
        """执行合并流程"""
        # 1. 收集所有选中数据集的图片和标注
        # 2. 重新划分 train/val/test
        # 3. 如果 dedup=True，运行 pHash 去重
        # 4. 复制到 merged/{merged_name}/
        # 5. 写入 merged_info.json
        # 6. 返回统计信息
```

**处理流程：**
1. **收集文件**：遍历选中的数据集，收集所有图片和标注路径
2. **合并标注**：统一 class_id（同一池内类别相同，无需重映射）
3. **重新拆分**：随机打乱后按比例划分
4. **pHash 去重**（可选）：
   - 计算所有图片的 pHash 指纹
   - 相似度 > threshold 的只保留一张
   - 记录被删除的重复图片
5. **复制到输出**：按 train/val/test 结构复制文件
6. **写入元信息**：merged_info.json 记录来源和统计

### 3. pHash 去重集成

使用现有的 `pipeline/dedup/phash_dedup.py`（如存在）或新增去重模块。

## 前端改动

### `frontend/src/pages/PoolViewer.tsx`

在池详情页添加合并功能：

```tsx
// 新增状态
const [showMergeModal, setShowMergeModal] = useState(false);
const [selectedDatasets, setSelectedDatasets] = useState<string[]>([]);
const [mergedName, setMergedName] = useState('');

// 合并按钮（工具栏）
<Button onClick={() => setShowMergeModal(true)}>
  合并数据集
</Button>

// 合并弹窗 MergeModal
// - 数据集多选列表（带 Checkbox）
// - 合并名称输入
// - 去重选项（默认勾选）
// - 合并按钮
```

### `frontend/src/api/client.ts`

新增 API 方法：

```ts
mergePoolDatasets: (poolName: string, data: {
  dataset_names: string[];
  merged_name: string;
  dedup: boolean;
  train_ratio: number;
  val_ratio: number;
  test_ratio: number;
}) => client.post(`/pools/${poolName}/merge-datasets`, data),

getPoolMerged: (poolName: string) =>
  client.get(`/pools/${poolName}/merged`),

deletePoolMerged: (poolName: string, mergedName: string) =>
  client.delete(`/pools/${poolName}/merged/${mergedName}`),
```

## 数据模型

### `merged_info.json` 结构

```json
{
  "name": "hat-person-merged",
  "created_at": "2026-03-24T10:00:00",
  "source_datasets": ["VOC2028", "VOC2028_1"],
  "total_images": 4704,
  "after_dedup": 4500,
  "duplicates_removed": 204,
  "splits": {
    "train": 3150,
    "val": 900,
    "test": 450
  },
  "dedup_enabled": true,
  "dedup_threshold": 10
}
```

## 错误处理

| 场景 | 处理 |
|------|------|
| 数据集不存在 | 返回 404，提示哪些数据集不存在 |
| 选中了 0 或 1 个数据集 | 返回 400，提示至少选择 2 个 |
| 合并名称已存在 | 自动追加 `_1`, `_2` 序号 |
| 去重后数据为 0 | 返回警告但允许创建空合并 |
| 磁盘空间不足 | 返回 507 错误 |

## 实现步骤

1. 后端 - 新增 `PoolDatasetMerger` 类
2. 后端 - 新增 `/pools/{pool_name}/merge-datasets` API
3. 后端 - 新增 `/pools/{pool_name}/merged` 列表 API
4. 前端 - 在 `PoolViewer` 添加合并按钮和弹窗
5. 前端 - 调用合并 API，显示进度
6. 测试 - 验证合并、去重、删除功能

# 去重方法可视化配置设计

## 1. 概述

为数据池系统添加可视化的去重方法配置界面，支持在 **Phase 2 过滤阶段** 和 **合并时** 选择启用不同的去重方法。

## 2. 目标场景

| 场景 | 描述 | 现有支持 |
|------|------|---------|
| Phase 2 过滤 | Pipeline 处理过程中的去重配置 | 仅 pHash，可通过 YAML 配置 |
| 合并时 | MergeModal 中的去重选项 | 仅 pHash 开关 |

本次设计：**统一两处的去重配置 UI，支持多种去重方法**

## 3. 支持的去重方法

### 3.1 pHash (Perceptual Hash)
- **描述**: 基于图像 DCT 变换的感知哈希
- **参数**:
  - `enabled`: boolean - 是否启用
  - `hamming_threshold`: number (1-20, 默认 10) - 汉明距离阈值

### 3.2 AHash (Average Hash)
- **描述**: 基于均值化的感知哈希，对缩放不敏感
- **参数**:
  - `enabled`: boolean - 是否启用
  - `threshold`: number (1-20, 默认 10) - 汉明距离阈值

### 3.3 DHash (Difference Hash)
- **描述**: 基于梯度方向的感知哈希，对缩放和旋转更鲁棒
- **参数**:
  - `enabled`: boolean - 是否启用
  - `threshold`: number (1-20, 默认 10) - 汉明距离阈值

### 3.4 Clip Embedding (语义去重)
- **描述**: 使用 CLIP 模型提取图像 embedding，计算余弦相似度
- **参数**:
  - `enabled`: boolean - 是否启用
  - `similarity_threshold`: number (0.5-1.0, 默认 0.95) - 相似度阈值
  - `model`: enum ["clip_vit_b_32", "clip_vit_b_16", "clip_vit_l_14"] - **用户可选择**，默认 clip_vit_b_32
- **支持模型**:
  - `clip_vit_b_32` - 轻量快速，适合大规模数据
  - `clip_vit_b_16` - 平衡性能
  - `clip_vit_l_14` - 高精度，适合高质量要求

## 4. UI 设计

### 4.1 去重方法卡片组件

每个去重方法以可展开的卡片展示：

```
┌─────────────────────────────────────────────────────────┐
│  ☑ [方法名]                                    [展开 ▼] │
│                                                         │
│  (展开后显示参数配置)                                     │
└─────────────────────────────────────────────────────────┘
```

**卡片状态**:
- 默认折叠，显示方法名 + 启用开关 + 简要状态
- 展开后显示完整参数配置
- 禁用时灰显，参数不可编辑

### 4.2 Phase 2 过滤配置页

位置: PoolViewer 或独立的 FilterConfig 页面

```
┌─────────────────────────────────────────────────────────┐
│  去重方法配置                                            │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ☑ pHash 去重                               [展开] │  │
│  │   状态: 已启用 · Hamming 阈值: 10                   │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ☑ AHash 去重                               [展开] │  │
│  │   状态: 已启用 · 阈值: 10                           │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ☐ DHash 去重                               [展开] │  │
│  │   状态: 未启用                                     │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │ ☐ Clip Embedding 去重                     [展开] │  │
│  │   状态: 未启用                                     │  │
│  └───────────────────────────────────────────────────┘  │
│                                                         │
│  ┌───────────────────────────────────────────────────┐  │
│  │ 应用到当前池的过滤流程                    [执行]   │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 4.3 MergeModal 去重配置

扩展现有的 MergeModal，在"启用 pHash 去重"选项位置改为去重方法卡片列表。

```
┌─────────────────────────────────────────────────────────┐
│  合并数据集                                            │
├─────────────────────────────────────────────────────────┤
│  ...                                                    │
│  ┌─────────────────────────────────────────────────┐    │
│  │ ☑ pHash 去重                               [展开] │    │
│  └─────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────┐    │
│  │ ☐ Clip Embedding 去重                     [展开] │    │
│  └─────────────────────────────────────────────────┘    │
│  ...                                                    │
└─────────────────────────────────────────────────────────┘
```

## 5. 数据结构

### 5.1 去重配置 Schema

```typescript
interface DedupMethod {
  id: 'phash' | 'ahash' | 'dhash' | 'clip';
  enabled: boolean;
  params: Record<string, any>;
}

interface DedupConfig {
  methods: DedupMethod[];
  // 组合策略：固定为 'all'（交集）- 所有方法都检测到才标记为重复
  combination_strategy: 'all';
}

interface Phase2DedupConfig extends DedupConfig {
  pool_name: string;
}

interface MergeDedupConfig extends DedupConfig {
  pool_name: string;
  dataset_names: string[];
  merged_name: string;
}
```

### 5.2 API 请求/响应

**POST /api/pools/{pool}/filter/config**
```json
{
  "dedup_config": {
    "methods": [
      { "id": "phash", "enabled": true, "params": { "hamming_threshold": 10 } },
      { "id": "ahash", "enabled": true, "params": { "threshold": 8 } },
      { "id": "clip", "enabled": false, "params": { "similarity_threshold": 0.95, "model": "clip_vit_b_32" } }
    ],
    "combination_strategy": "any"
  }
}
```

**POST /api/pools/{pool}/merge**
```json
{
  "dataset_names": ["ds1", "ds2"],
  "merged_name": "merged_v1",
  "dedup_config": { ... }
}
```

## 6. 后端改动

### 6.1 去重方法实现

| 方法 | 实现文件 | 说明 |
|------|---------|------|
| pHash | `backend/pipeline/dedup/phash.py` | 已有，复用 |
| AHash | `backend/pipeline/dedup/ahash.py` | 新增 |
| DHash | `backend/pipeline/dedup/dhash.py` | 新增 |
| Clip | `backend/pipeline/dedup/clip_dedup.py` | 已有，扩展 |

### 6.2 统一去重接口

```python
class Deduplicator:
    """统一去重接口，使用交集策略"""

    def __init__(self, config: DedupConfig):
        self.methods = []
        for method_cfg in config.methods:
            if method_cfg.enabled:
                self.methods.append(self._create_method(method_cfg))

    def deduplicate(self, images: List[Image]) -> List[str]:
        """返回需要移除的图片路径列表
        使用交集策略：只有当 ALL 启用的方法都认为某图片是重复时，才移除
        """
        if not self.methods:
            return []

        # 每个方法返回自己的重复集合
        method_results: List[Set[str]] = []
        for method in self.methods:
            removed = method.find_duplicates(images)
            method_results.append(set(removed))

        # 取交集：只有在所有方法中都出现的才算重复
        if not method_results:
            return []

        to_remove = method_results[0]
        for result_set in method_results[1:]:
            to_remove = to_remove.intersection(result_set)

        return list(to_remove)
```

### 6.3 质量过滤模块扩展

修改 `backend/pipeline/filter/quality_filter.py`:
- `QualityFilter` 类支持 `DedupConfig` 参数
- 集成新的去重方法

### 6.4 合并模块扩展

修改 `backend/services/pool_merger.py`:
- `PoolDatasetMerger.merge_datasets()` 支持 `DedupConfig` 参数
- 支持多种去重方法

## 7. 前端改动

### 7.1 组件结构

```
frontend/src/components/dedup/
├── DedupMethodCard.tsx      # 单个去重方法卡片
├── DedupConfigPanel.tsx     # 去重配置面板（多个卡片）
├── DedupSliderParam.tsx     # 滑条参数组件
├── DedupSelectParam.tsx    # 下拉选择参数组件
└── index.ts
```

### 7.2 新增/修改页面

1. **Phase2FilterConfig 页面** - 在 PoolViewer 中新增或作为独立路由
2. **MergeModal 扩展** - 将现有的 dedup 开关替换为 DedupConfigPanel

### 7.3 API 客户端

```typescript
// frontend/src/api/client.ts
interface DedupConfig {
  methods: Array<{
    id: 'phash' | 'ahash' | 'dhash' | 'clip';
    enabled: boolean;
    params: Record<string, any>;
  }>;
  combination_strategy: 'any' | 'all';
}

// 新增 API 方法
setPoolDedupConfig(poolName: string, config: DedupConfig): Promise<void>
getPoolDedupConfig(poolName: string): Promise<DedupConfig>
```

## 8. 实现顺序

1. **Phase 1**: 后端 - 实现 AHash/DHash 去重方法
2. **Phase 2**: 后端 - 统一去重接口 Deduplicator
3. **Phase 3**: 前端 - DedupMethodCard 组件
4. **Phase 4**: 前端 - DedupConfigPanel + MergeModal 扩展
5. **Phase 5**: 前端 - Phase2FilterConfig 页面
6. **Phase 6**: 集成测试 + 调优

## 9. 已确认决策

- [x] Clip 去重的模型选择 - **用户可选择** (ViT-B/32, ViT-B/16, ViT-L/14)
- [x] 组合策略 - **交集 (all)** - 所有方法都检测到才移除
- [x] 预览功能 - **不需要** - 直接应用，后续可修改

## 10. 实现顺序

1. **Phase 1**: 后端 - 实现 AHash/DHash 去重方法
2. **Phase 2**: 后端 - 统一去重接口 Deduplicator（交集策略）
3. **Phase 3**: 前端 - DedupMethodCard 组件
4. **Phase 4**: 前端 - DedupConfigPanel + MergeModal 扩展
5. **Phase 5**: 前端 - Phase2FilterConfig 页面
6. **Phase 6**: 集成测试

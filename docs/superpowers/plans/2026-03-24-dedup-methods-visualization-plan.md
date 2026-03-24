# 去重方法可视化配置实现计划

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为数据池系统添加可视化的多方法去重配置界面，支持 pHash、AHash、DHash、Clip Embedding 四种去重方法，在 Phase 2 过滤和合并时均可配置。

**Architecture:**
- 后端：新增 AHash/DHash 实现类，扩展现有 pHash/Clip，实现统一 Deduplicator 接口支持交集策略
- 前端：新增 DedupMethodCard + DedupConfigPanel 组件，替换/扩展现有 MergeModal 中的去重配置
- API：新增 dedup config 的读取/保存接口

**Tech Stack:**
- Backend: Python, imagehash, PIL, cv2, faiss (optional)
- Frontend: React, TypeScript, Tailwind CSS
- API: FastAPI

---

## File Structure

### Backend

| 文件 | 操作 | 职责 |
|------|------|------|
| `backend/pipeline/dedup/ahash.py` | 新建 | AHash 去重实现 |
| `backend/pipeline/dedup/dhash.py` | 新建 | DHash 去重实现 |
| `backend/pipeline/dedup/base.py` | 新建 | 去重基类 + 统一接口 |
| `backend/pipeline/dedup/registry.py` | 新建 | 去重方法注册表 |
| `backend/pipeline/filter/quality_filter.py` | 修改 | 集成新的去重配置 |
| `backend/services/pool_merger.py` | 修改 | 支持多方法去重 |
| `backend/api/pools.py` | 修改 | 新增 dedup config API |
| `backend/core/config.py` | 修改 | 扩展配置类型 |

### Frontend

| 文件 | 操作 | 职责 |
|------|------|------|
| `frontend/src/components/dedup/DedupMethodCard.tsx` | 新建 | 单个去重方法卡片 |
| `frontend/src/components/dedup/DedupConfigPanel.tsx` | 新建 | 去重配置面板 |
| `frontend/src/components/dedup/DedupSliderParam.tsx` | 新建 | 滑条参数组件 |
| `frontend/src/components/dedup/index.ts` | 新建 | 导出组件 |
| `frontend/src/pages/PoolViewer.tsx` | 修改 | 集成去重配置入口 |
| `frontend/src/api/client.ts` | 修改 | 新增 dedup API 方法 |
| `frontend/src/types/index.ts` | 修改 | 新增 DedupConfig 类型 |

---

## Chunk 1: 后端 - 去重方法实现

### Task 1: 创建去重基类和接口

**Files:**
- Create: `backend/pipeline/dedup/base.py`
- Test: `tests/backend/pipeline/dedup/test_base.py`

- [ ] **Step 1: 创建测试文件**

```python
# tests/backend/pipeline/dedup/test_base.py
import pytest
from backend.pipeline.dedup.base import BaseDeduplicator, DedupResult

class TestBaseDeduplicator:
    def test_abstract_class_cannot_be_instantiated(self):
        with pytest.raises(TypeError):
            BaseDeduplicator()

class TestDedupResult:
    def test_dedup_result_creation(self):
        result = DedupResult(
            original_path="test.jpg",
            duplicate_of="original.jpg",
            method="phash",
            similarity=0.95
        )
        assert result.original_path == "test.jpg"
        assert result.duplicate_of == "original.jpg"
        assert result.method == "phash"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /Users/frontis/Desktop/SH/data_pool_system
pytest tests/backend/pipeline/dedup/test_base.py -v
# Expected: FAIL - module not found
```

- [ ] **Step 3: 创建基类实现**

```python
# backend/pipeline/dedup/base.py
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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/backend/pipeline/dedup/test_base.py -v
# Expected: PASS
```

- [ ] **Step 5: Commit**

```bash
git add backend/pipeline/dedup/base.py tests/backend/pipeline/dedup/
git commit -m "feat(dedup): add base deduplicator class and interface"
```

---

### Task 2: 实现 AHash 去重

**Files:**
- Create: `backend/pipeline/dedup/ahash.py`
- Test: `tests/backend/pipeline/dedup/test_ahash.py`

- [ ] **Step 1: 创建测试文件**

```python
# tests/backend/pipeline/dedup/test_ahash.py
import pytest
from pathlib import Path
from backend.pipeline.dedup.ahash import AHashDeduplicator

class TestAHashDeduplicator:
    def test_name(self):
        dedup = AHashDeduplicator()
        assert dedup.name() == "ahash"

    def test_ahash_computation(self):
        from PIL import Image
        import tempfile

        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            img = Image.new('RGB', (100, 100), color='red')
            img.save(f.name)
            f.seek(0)

            dedup = AHashDeduplicator()
            hash_result = dedup.compute_hash(f.name)

            assert isinstance(hash_result, str)
            assert len(hash_result) == 16  # AHash 是 64 位，16 字符

            Path(f.name).unlink()
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/backend/pipeline/dedup/test_ahash.py -v
# Expected: FAIL - module not found
```

- [ ] **Step 3: 创建 AHash 实现**

```python
# backend/pipeline/dedup/ahash.py
from PIL import Image
import imagehash
from typing import List, Set
from .base import BaseDeduplicator

class AHashDeduplicator(BaseDeduplicator):
    """Average Hash 去重"""

    def name(self) -> str:
        return "ahash"

    def compute_hash(self, image_path: str) -> str:
        """计算 AHash"""
        img = Image.open(image_path).convert('RGB')
        return str(imagehash.average_hash(img))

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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/backend/pipeline/dedup/test_ahash.py -v
# Expected: PASS
```

- [ ] **Step 5: Commit**

```bash
git add backend/pipeline/dedup/ahash.py tests/backend/pipeline/dedup/
git commit -m "feat(dedup): implement AHash deduplication"
```

---

### Task 3: 实现 DHash 去重

**Files:**
- Create: `backend/pipeline/dedup/dhash.py`
- Test: `tests/backend/pipeline/dedup/test_dhash.py`

- [ ] **Step 1: 创建测试文件**

```python
# tests/backend/pipeline/dedup/test_dhash.py
import pytest
from pathlib import Path
from backend.pipeline.dedup.dhash import DHashDeduplicator

class TestDHashDeduplicator:
    def test_name(self):
        dedup = DHashDeduplicator()
        assert dedup.name() == "dhash"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/backend/pipeline/dedup/test_dhash.py -v
```

- [ ] **Step 3: 创建 DHash 实现**

```python
# backend/pipeline/dedup/dhash.py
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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/backend/pipeline/dedup/test_dhash.py -v
```

- [ ] **Step 5: Commit**

```bash
git add backend/pipeline/dedup/dhash.py tests/backend/pipeline/dedup/
git commit -m "feat(dedup): implement DHash deduplication"
```

---

### Task 4: 创建去重方法注册表

**Files:**
- Create: `backend/pipeline/dedup/registry.py`
- Modify: `backend/pipeline/dedup/phash.py` (继承 BaseDeduplicator)
- Modify: `backend/pipeline/dedup/clip_dedup.py` (继承 BaseDeduplicator)

- [ ] **Step 1: 创建注册表**

```python
# backend/pipeline/dedup/registry.py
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
```

- [ ] **Step 2: Commit**

```bash
git add backend/pipeline/dedup/registry.py
git commit -m "feat(dedup): add deduplication registry"
```

---

### Task 5: 实现交集策略的统一去重器

**Files:**
- Create: `backend/pipeline/dedup/unified.py`
- Test: `tests/backend/pipeline/dedup/test_unified.py`

- [ ] **Step 1: 创建测试文件**

```python
# tests/backend/pipeline/dedup/test_unified.py
import pytest
from backend.pipeline.dedup.unified import UnifiedDeduplicator
from backend.pipeline.dedup.ahash import AHashDeduplicator
from backend.pipeline.dedup.dhash import DHashDeduplicator

class TestUnifiedDeduplicator:
    def test_intersection_strategy(self):
        """测试交集策略：只有所有方法都标记为重复才移除"""
        config = {
            'methods': [
                {'id': 'ahash', 'enabled': True, 'params': {'threshold': 10}},
                {'id': 'dhash', 'enabled': True, 'params': {'threshold': 10}},
            ]
        }

        dedup = UnifiedDeduplicator(config)

        # Mock 各个方法的结果
        dedup.methods = [
            MockMethod({'dup1.jpg', 'dup2.jpg'}),  # ahash 标记 dup1, dup2
            MockMethod({'dup1.jpg', 'dup3.jpg'}),  # dhash 标记 dup1, dup3
        ]

        result = dedup.deduplicate([])
        # 交集应该只有 dup1.jpg
        assert 'dup1.jpg' in result
        assert 'dup2.jpg' not in result
        assert 'dup3.jpg' not in result

class MockMethod:
    def __init__(self, removed_set):
        self.removed_set = removed_set

    def find_duplicates(self, images):
        return self.removed_set
```

- [ ] **Step 2: 运行测试确认失败**

```bash
pytest tests/backend/pipeline/dedup/test_unified.py -v
```

- [ ] **Step 3: 创建统一去重器**

```python
# backend/pipeline/dedup/unified.py
from typing import List, Set, Dict, Any
from .base import BaseDeduplicator
from .registry import DedupRegistry

class UnifiedDeduplicator:
    """
    统一去重器，支持多种去重方法
    使用交集策略：只有当 ALL 启用的方法都认为某图片是重复时，才移除
    """

    def __init__(self, config: Dict[str, Any]):
        self.methods: List[BaseDeduplicator] = []

        for method_cfg in config.get('methods', []):
            if method_cfg.get('enabled', False):
                method = DedupRegistry.get(
                    method_cfg['id'],
                    **method_cfg.get('params', {})
                )
                self.methods.append(method)

    def deduplicate(self, images: List[Dict[str, Any]]) -> List[str]:
        """
        执行去重，返回需要移除的图片路径列表
        使用交集策略
        """
        if not self.methods:
            return []

        # 获取每个方法的重复集合
        method_results: List[Set[str]] = []
        for method in self.methods:
            removed = method.find_duplicates(images)
            method_results.append(set(removed))

        # 取交集
        to_remove = method_results[0]
        for result_set in method_results[1:]:
            to_remove = to_remove.intersection(result_set)

        return list(to_remove)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
pytest tests/backend/pipeline/dedup/test_unified.py -v
```

- [ ] **Step 5: Commit**

```bash
git add backend/pipeline/dedup/unified.py tests/backend/pipeline/dedup/
git commit -m "feat(dedup): implement unified deduplicator with intersection strategy"
```

---

## Chunk 2: 后端 - 集成和 API

### Task 6: 修改 PoolMerger 支持多方法去重

**Files:**
- Modify: `backend/services/pool_merger.py`

- [ ] **Step 1: 修改 merge_datasets 方法签名**

```python
# 在 PoolDatasetMerger.merge_datasets 中添加 dedup_config 参数
def merge_datasets(
    self,
    dataset_names: List[str],
    merged_name: str,
    dedup: bool = True,
    train_ratio: float = 0.7,
    val_ratio: float = 0.2,
    test_ratio: float = 0.1,
    seed: int = 42,
    dedup_config: Dict[str, Any] = None,  # 新增
) -> dict:
```

- [ ] **Step 2: 修改去重逻辑使用新的统一去重器**

```python
# 在 _phash_dedup 之后添加新方法
def _multi_method_dedup(self, samples: List[dict], dedup_config: Dict) -> tuple:
    """使用多种方法进行去重（交集策略）"""
    from backend.pipeline.dedup.unified import UnifiedDeduplicator

    # 转换为统一格式
    images = [{'image_path': s['image_path']} for s in samples]

    deduplicator = UnifiedDeduplicator(dedup_config)
    to_remove = set(deduplicator.deduplicate(images))

    unique_samples = [s for s in samples if str(s['image_path']) not in to_remove]
    return unique_samples, len(to_remove)
```

- [ ] **Step 3: 修改主流程使用 dedup_config**

```python
# 在 merge_datasets 中替换原来的 dedup 调用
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
```

- [ ] **Step 4: Commit**

```bash
git add backend/services/pool_merger.py
git commit -m "feat(dedup): support multiple dedup methods with intersection strategy in merger"
```

---

### Task 7: 修改 API 支持 dedup config

**Files:**
- Modify: `backend/api/pools.py`

- [ ] **Step 1: 添加 DedupConfig 模型**

```python
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class DedupMethodConfig(BaseModel):
    id: str
    enabled: bool = False
    params: Dict[str, Any] = {}

class DedupConfig(BaseModel):
    methods: List[DedupMethodConfig] = []
    combination_strategy: str = "all"

class MergeRequest(BaseModel):
    dataset_names: List[str]
    merged_name: str
    dedup: bool = True
    train_ratio: float = 0.7
    val_ratio: float = 0.2
    test_ratio: float = 0.1
    dedup_config: Optional[DedupConfig] = None  # 新增
```

- [ ] **Step 2: Commit**

```bash
git add backend/api/pools.py
git commit -m "feat(api): add DedupConfig model to pools API"
```

---

## Chunk 3: 前端 - 去重配置组件

### Task 8: 创建 DedupMethodCard 组件

**Files:**
- Create: `frontend/src/components/dedup/DedupMethodCard.tsx`

- [ ] **Step 1: 创建组件**

```typescript
// frontend/src/components/dedup/DedupMethodCard.tsx
import { useState, type ReactNode } from 'react';
import { clsx } from 'clsx';
import { ChevronDown, ChevronUp } from 'lucide-react';

interface DedupMethodCardProps {
  id: string;
  name: string;
  description?: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  params?: ReactNode;
  defaultExpanded?: boolean;
}

export function DedupMethodCard({
  id,
  name,
  description,
  enabled,
  onToggle,
  params,
  defaultExpanded = false,
}: DedupMethodCardProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  return (
    <div
      className={clsx(
        'rounded-xl border transition-all duration-200',
        enabled
          ? 'bg-white/5 border-primary/30'
          : 'bg-surface border-white/10 opacity-60'
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          {/* Toggle */}
          <button
            type="button"
            onClick={() => onToggle(!enabled)}
            className={clsx(
              'w-10 h-6 rounded-full transition-colors duration-200 relative',
              enabled ? 'bg-primary' : 'bg-slate-600'
            )}
          >
            <div
              className={clsx(
                'absolute top-1 w-4 h-4 bg-white rounded-full transition-transform duration-200',
                enabled ? 'translate-x-5' : 'translate-x-1'
              )}
            />
          </button>

          <div>
            <h4 className="text-sm font-medium text-white">{name}</h4>
            {description && (
              <p className="text-xs text-slate-500">{description}</p>
            )}
          </div>
        </div>

        {/* Expand/Collapse */}
        {params && (
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-300"
          >
            {expanded ? (
              <>
                <ChevronUp className="w-4 h-4" />
                收起
              </>
            ) : (
              <>
                <ChevronDown className="w-4 h-4" />
                展开
              </>
            )}
          </button>
        )}
      </div>

      {/* Params Panel */}
      {params && expanded && (
        <div className="px-4 pb-4 pt-2 border-t border-white/5">
          {params}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/dedup/DedupMethodCard.tsx
git commit -m "feat(frontend): add DedupMethodCard component"
```

---

### Task 9: 创建 DedupSliderParam 组件

**Files:**
- Create: `frontend/src/components/dedup/DedupSliderParam.tsx`

- [ ] **Step 1: 创建组件**

```typescript
// frontend/src/components/dedup/DedupSliderParam.tsx
import { useState } from 'react';
import { clsx } from 'clsx';
import { Minus, Plus } from 'lucide-react';

interface DedupSliderParamProps {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  step?: number;
  formatValue?: (value: number) => string;
}

export function DedupSliderParam({
  label,
  value,
  onChange,
  min,
  max,
  step = 1,
  formatValue = (v) => v.toString(),
}: DedupSliderParamProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [inputValue, setInputValue] = useState(value.toString());

  const percent = ((value - min) / (max - min)) * 100;

  const handleSliderChange = (newValue: number) => {
    onChange(newValue);
  };

  const startEditing = () => {
    setIsEditing(true);
    setInputValue(value.toString());
  };

  const commitEdit = () => {
    const numValue = parseFloat(inputValue);
    if (!isNaN(numValue)) {
      const clampedValue = Math.max(min, Math.min(max, numValue));
      onChange(Math.round(clampedValue / step) * step);
    }
    setIsEditing(false);
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-400">{label}</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleSliderChange(Math.max(min, value - step))}
            disabled={value <= min}
            className="w-6 h-6 rounded bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30"
          >
            <Minus className="w-3 h-3 text-slate-400" />
          </button>

          {isEditing ? (
            <input
              type="number"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onBlur={commitEdit}
              onKeyDown={(e) => e.key === 'Enter' && commitEdit()}
              autoFocus
              className="w-14 h-7 px-2 text-center bg-background border border-primary rounded text-white text-xs"
            />
          ) : (
            <button
              type="button"
              onClick={startEditing}
              className="px-2 py-1 text-xs text-primary-light hover:bg-white/10 rounded"
            >
              {formatValue(value)}
            </button>
          )}

          <button
            type="button"
            onClick={() => handleSliderChange(Math.min(max, value + step))}
            disabled={value >= max}
            className="w-6 h-6 rounded bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 disabled:opacity-30"
          >
            <Plus className="w-3 h-3 text-slate-400" />
          </button>
        </div>
      </div>

      {/* Slider track */}
      <div className="relative h-2 px-1">
        <div className="absolute inset-0 top-1/2 -translate-y-1/2 bg-white/10 rounded-full" />
        <div
          className="absolute top-1/2 -translate-y-1/2 h-2 rounded-full bg-gradient-to-r from-primary to-primary-light"
          style={{ width: `${percent}%` }}
        />
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => handleSliderChange(Number(e.target.value))}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
        />
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/dedup/DedupSliderParam.tsx
git commit -m "feat(frontend): add DedupSliderParam component"
```

---

### Task 10: 创建 DedupConfigPanel 组件

**Files:**
- Create: `frontend/src/components/dedup/DedupConfigPanel.tsx`
- Create: `frontend/src/components/dedup/index.ts`

- [ ] **Step 1: 创建 DedupConfigPanel**

```typescript
// frontend/src/components/dedup/DedupConfigPanel.tsx
import { DedupMethodCard } from './DedupMethodCard';
import { DedupSliderParam } from './DedupSliderParam';
import { SelectFilter } from '../ui/Filter';

export interface DedupMethod {
  id: 'phash' | 'ahash' | 'dhash' | 'clip';
  enabled: boolean;
  params: Record<string, any>;
}

export interface DedupConfig {
  methods: DedupMethod[];
}

interface DedupConfigPanelProps {
  config: DedupConfig;
  onChange: (config: DedupConfig) => void;
}

const METHOD_INFO = {
  phash: { name: 'pHash', description: '基于 DCT 变换的感知哈希' },
  ahash: { name: 'AHash', description: '基于均值化的感知哈希' },
  dhash: { name: 'DHash', description: '基于梯度方向的感知哈希' },
  clip: { name: 'Clip Embedding', description: '使用 AI 判断语义相似度' },
};

export function DedupConfigPanel({ config, onChange }: DedupConfigPanelProps) {
  const updateMethod = (id: string, updates: Partial<DedupMethod>) => {
    const newMethods = config.methods.map((m) =>
      m.id === id ? { ...m, ...updates } : m
    );
    onChange({ ...config, methods: newMethods });
  };

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-slate-300">去重方法配置</h4>
      <p className="text-xs text-slate-500">
        启用多个方法时，使用交集策略：只有所有方法都认为重复才移除
      </p>

      {config.methods.map((method) => {
        const info = METHOD_INFO[method.id];
        if (!info) return null;

        return (
          <DedupMethodCard
            key={method.id}
            id={method.id}
            name={info.name}
            description={info.description}
            enabled={method.enabled}
            onToggle={(enabled) => updateMethod(method.id, { enabled })}
            defaultExpanded={method.enabled}
            params={
              <div className="space-y-4">
                {method.id === 'phash' && (
                  <DedupSliderParam
                    label="Hamming 距离阈值"
                    value={method.params.hamming_threshold ?? 10}
                    onChange={(v) =>
                      updateMethod(method.id, {
                        params: { ...method.params, hamming_threshold: v },
                      })
                    }
                    min={1}
                    max={20}
                  />
                )}

                {(method.id === 'ahash' || method.id === 'dhash') && (
                  <DedupSliderParam
                    label="阈值"
                    value={method.params.threshold ?? 10}
                    onChange={(v) =>
                      updateMethod(method.id, {
                        params: { ...method.params, threshold: v },
                      })
                    }
                    min={1}
                    max={20}
                  />
                )}

                {method.id === 'clip' && (
                  <>
                    <DedupSliderParam
                      label="相似度阈值"
                      value={method.params.similarity_threshold ?? 0.95}
                      onChange={(v) =>
                        updateMethod(method.id, {
                          params: { ...method.params, similarity_threshold: v },
                        })
                      }
                      min={0.5}
                      max={1.0}
                      step={0.01}
                      formatValue={(v) => v.toFixed(2)}
                    />
                    <SelectFilter
                      label="CLIP 模型"
                      value={method.params.model || 'clip_vit_b_32'}
                      onChange={(v) =>
                        updateMethod(method.id, {
                          params: { ...method.params, model: v },
                        })
                      }
                      options={[
                        { value: 'clip_vit_b_32', label: 'ViT-B/32 (轻量快速)' },
                        { value: 'clip_vit_b_16', label: 'ViT-B/16 (平衡)' },
                        { value: 'clip_vit_l_14', label: 'ViT-L/14 (高精度)' },
                      ]}
                    />
                  </>
                )}
              </div>
            }
          />
        );
      })}
    </div>
  );
}
```

- [ ] **Step 2: 创建 index.ts 导出**

```typescript
// frontend/src/components/dedup/index.ts
export { DedupMethodCard } from './DedupMethodCard';
export { DedupSliderParam } from './DedupSliderParam';
export { DedupConfigPanel } from './DedupConfigPanel';
export type { DedupMethod, DedupConfig } from './DedupConfigPanel';
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/dedup/
git commit -m "feat(frontend): add DedupConfigPanel component with all dedup methods"
```

---

### Task 11: 扩展 MergeModal 使用新的去重配置

**Files:**
- Modify: `frontend/src/pages/PoolViewer.tsx`
- Modify: `frontend/src/api/client.ts`
- Modify: `frontend/src/types/index.ts`

- [ ] **Step 1: 更新 types**

```typescript
// frontend/src/types/index.ts
export interface DedupMethod {
  id: 'phash' | 'ahash' | 'dhash' | 'clip';
  enabled: boolean;
  params: Record<string, any>;
}

export interface DedupConfig {
  methods: DedupMethod[];
}
```

- [ ] **Step 2: 更新 API client**

```typescript
// frontend/src/api/client.ts
// 在 MergePoolDatasetsRequest 中添加 dedup_config
interface MergePoolDatasetsRequest {
  dataset_names: string[];
  merged_name: string;
  dedup: boolean;
  train_ratio: number;
  val_ratio: number;
  test_ratio: number;
  dedup_config?: DedupConfig;  // 新增
}
```

- [ ] **Step 3: 更新 MergeModal**

将现有的 pHash 去重开关替换为 DedupConfigPanel

```typescript
// 在 MergeModal 中替换 dedup 部分
// 替换前:
// <ToggleFilter
//   label="启用 pHash 去重"
//   checked={dedup}
//   onChange={setDedup}
// />

// 替换后:
<DedupConfigPanel
  config={dedupConfig}
  onChange={setDedupConfig}
/>
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/PoolViewer.tsx frontend/src/api/client.ts frontend/src/types/index.ts
git commit -m "feat(frontend): integrate DedupConfigPanel into MergeModal"
```

---

### Task 12: 添加 Phase 2 过滤配置页面入口

**Files:**
- Modify: `frontend/src/pages/PoolViewer.tsx` - 添加"过滤配置"按钮
- Create: `frontend/src/pages/FilterConfig.tsx` - 过滤配置页面

- [ ] **Step 1: 在 PoolViewer Header 添加配置按钮**

```typescript
// PoolViewer.tsx
// 在返回按钮旁边添加配置按钮
<div className="flex items-center gap-2">
  <Button
    variant="secondary"
    size="sm"
    leftIcon={<Settings className="w-4 h-4" />}
    onClick={() => setShowFilterConfig(true)}
  >
    过滤配置
  </Button>
</div>
```

- [ ] **Step 2: 创建 FilterConfig 页面组件**

```typescript
// frontend/src/pages/FilterConfig.tsx
// 类似 PoolViewer 的 FilterConfigPanel
// 使用 DedupConfigPanel 配置去重方法
// 提供"应用到过滤"按钮调用 API
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/FilterConfig.tsx frontend/src/pages/PoolViewer.tsx
git commit -m "feat(frontend): add Phase 2 filter config page"
```

---

## Chunk 4: 集成和测试

### Task 13: 创建测试目录结构

- [ ] **Step 1: 创建测试目录**

```bash
mkdir -p tests/backend/pipeline/dedup/
```

- [ ] **Step 2: Commit**

```bash
git add tests/backend/pipeline/dedup/
git commit -m "chore: create dedup test directory"
```

---

### Task 14: 集成测试

- [ ] **Step 1: 运行后端测试**

```bash
cd /Users/frontis/Desktop/SH/data_pool_system
pytest tests/backend/pipeline/dedup/ -v
```

- [ ] **Step 2: 运行前端构建检查**

```bash
cd frontend
npm run build
```

- [ ] **Step 3: Commit 集成测试**

```bash
git add -A
git commit -m "feat: complete dedup methods visualization feature"
```

---

## 总结

实现顺序：
1. ✅ 后端基类和接口
2. ✅ AHash/DHash 实现
3. ✅ 统一去重器（交集策略）
4. ✅ API 扩展
5. ✅ 前端 DedupConfigPanel
6. ✅ MergeModal 集成
7. ✅ Phase 2 过滤配置页面

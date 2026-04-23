# AutoVD 系统设计规格书

> 面向视觉任务的数据基础设施系统
> 版本: v1.0 | 日期: 2026-03-20

---

## 1. 项目概述

### 1.1 背景

AutoVD 将现有的 data_pool_system（私有图像数据整合池）从 CLI 工具升级为前后端分离的 Web 系统，为团队提供可视化数据管理界面。

### 1.2 目标

- 提供数据集上传、预览、处理、报告的完整 UI 流程
- 支持 Pipeline 任务队列、实时进度推送、多任务并发
- 复用现有 pipeline 逻辑，保持向后兼容

### 1.3 范围（本期 MVP）

**包含：**
- 数据集管理（上传/预览/删除/状态追踪）
- Pipeline 任务系统（创建任务、实时进度、并发控制）
- 类别池管理（查看池状态、分布报告）
- 跨池合并

**不包含（后续迭代）：**
- 多用户权限系统
- API Token 开放接口
- 数据版本管理

---

## 2. 技术架构

### 2.1 技术栈

| 层级 | 技术 | 选型理由 |
|------|------|---------|
| 前端框架 | React 18 + Vite + TypeScript | 生态成熟，TS 提升代码质量 |
| UI 组件 | shadcn/ui + Tailwind CSS | 专业感强，组件可控 |
| 图表 | Recharts | React 原生，API 简洁 |
| 状态管理 | Zustand | 轻量、够用 |
| HTTP 客户端 | Axios + TanStack Query | 请求缓存、自动刷新 |
| 后端框架 | FastAPI (Python 3.12) | 与现有 data_pool 同语言，自动 OpenAPI |
| 数据库 | SQLite（开发）/ PostgreSQL（生产） | 无缝切换 |
| 任务队列 | FastAPI BackgroundTasks + 磁盘持久化 | 初期够用，后续可扩 Celery |
| WebSocket | FastAPI 原生 WebSocket | 实时进度推送 |
| 文件存储 | 本地文件系统（/data_pool/） | 兼容 NAS 和本地磁盘 |

### 2.2 系统架构

```
┌──────────────────────────────────────────────────────────────┐
│                      Frontend (React)                        │
│   /datasets  /upload  /jobs/:id  /pools  /report/:id        │
└────────────────────────┬─────────────────────────────────────┘
                         │ HTTP + WebSocket
┌────────────────────────┴─────────────────────────────────────┐
│                    Backend (FastAPI)                         │
│                                                              │
│  REST API Server          WebSocket Manager                  │
│  • datasets/              • 连接池管理                        │
│  • pools/                 • 实时进度推送                      │
│  • jobs/                  • 心跳检测                         │
│  • upload/                                                    │
│                                                              │
│  ┌─────────────┐     ┌─────────────────┐                    │
│  │Task Queue   │────▶│ Pipeline Worker │                    │
│  │(in-memory + │     │ (复用 pipeline.py)│                   │
│  │ disk persist)│     └─────────────────┘                    │
│  └─────────────┘                                             │
│                                                              │
│  ┌─────────────────────────────────────────┐                 │
│  │  SQLite / PostgreSQL                    │                 │
│  │  datasets | jobs | pool_metadata         │                 │
│  └─────────────────────────────────────────┘                 │
└──────────────────────────────────────────────────────────────┘
```

---

## 3. 数据模型

### 3.1 Dataset（数据集）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| name | str | 数据集名称 |
| pool_type | str | fire / hardhat / vest |
| source_format | str | coco / voc / yolo / labelme |
| raw_path | Path | 原始文件路径 |
| status | enum | raw → unified → filtered → split → final |
| image_count | int | 图片总数 |
| class_count | int | 类别数 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 3.2 Job（处理任务）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| dataset_id | UUID | 外键 → Dataset |
| pool_name | str | 类别池名 |
| phase | str | 1 / 2 / 3 / 4 / all |
| status | enum | pending → running → completed / failed / cancelled |
| progress | int | 0-100 |
| error_message | str | 失败原因 |
| result_summary | JSON | {passed, filtered, errors} |
| created_at | datetime | 创建时间 |
| started_at | datetime | 开始时间 |
| completed_at | datetime | 完成时间 |

---

## 4. API 设计

### 4.1 数据集管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/datasets` | 列表（分页、过滤 by pool_type/status） |
| POST | `/api/datasets/upload` | 上传原始数据集（ multipart/form-data ） |
| GET | `/api/datasets/{id}` | 详情 |
| DELETE | `/api/datasets/{id}` | 删除（同时删除 raw_path） |
| GET | `/api/datasets/{id}/preview` | 预览（前 9 张图片+标注） |

### 4.2 任务管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/jobs` | 创建 Pipeline 任务 |
| GET | `/api/jobs` | 列表（过滤 by status） |
| GET | `/api/jobs/{id}` | 详情+进度 |
| DELETE | `/api/jobs/{id}` | 取消任务 |
| GET | `/api/jobs/{id}/stream` | **WebSocket** 实时进度流 |

### 4.3 类别池

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/pools` | 所有类别池列表 |
| GET | `/api/pools/{name}` | 单池详情 |
| GET | `/api/pools/{name}/distribution` | 分布报告数据（JSON） |
| POST | `/api/pools/merge` | 创建跨池合并任务 |

### 4.4 系统

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/config` | 当前系统配置（只读） |

---

## 5. WebSocket 协议

### 5.1 连接

```
GET /api/jobs/{job_id}/stream
Upgrade: websocket
```

### 5.2 服务器推送消息格式

```json
// 进度更新
{"type": "progress", "job_id": "xxx", "progress": 45, "phase": "2", "message": "质量过滤中"}

// 阶段完成
{"type": "phase_complete", "job_id": "xxx", "phase": "2", "summary": {...}}

// 任务完成
{"type": "completed", "job_id": "xxx", "result": {...}}

// 任务失败
{"type": "failed", "job_id": "xxx", "error": "错误信息"}

// 心跳
{"type": "ping"}
```

### 5.3 客户端消息

```json
// 订阅任务
{"action": "subscribe", "job_id": "xxx"}

// 取消订阅
{"action": "unsubscribe", "job_id": "xxx"}
```

---

## 6. 前端页面结构

| 路径 | 页面 | 主要功能 |
|------|------|---------|
| `/` | Dashboard | 全局状态、快捷入口、最近任务 |
| `/datasets` | 数据集列表 | 卡片/表格切换、状态过滤、上传入口 |
| `/datasets/new` | 上传向导 | 拖拽上传、格式自动检测、池类型选择 |
| `/datasets/:id` | 数据集详情 | 预览图片、标注查看、创建处理任务 |
| `/datasets/:id/result` | 处理结果 | 图片浏览、分布报告、导出 |
| `/pools` | 类别池总览 | 各池状态、数据量统计 |
| `/pools/:name` | 单池详情 | 汇总分析、跨池合并入口 |
| `/jobs` | 任务列表 | 全部/运行中/完成/失败 选项卡 |
| `/jobs/:id` | 任务详情 | 实时进度条、分阶段状态、日志 |
| `/settings` | 系统配置 | 阈值配置、存储路径 |

---

## 7. 复用现有代码

### 7.1 复用的模块

| 原模块 | 复用方式 |
|--------|---------|
| `src/pipeline.py` | Pipeline Worker 直接调用 `PoolPipeline.run_all()` |
| `src/ingest/converter.py` | 数据接入服务调用 `DataIngestor` |
| `src/filter/quality_filter.py` | 质量过滤服务调用 `QualityFilter` |
| `src/registry/class_registry.py` | 类别映射服务调用 `ClassRegistry` |
| `src/split/splitter.py` | 数据拆分服务调用 `DatasetSplitter` |
| `src/output/builder.py` | 输出构建服务调用 `DatasetOutputBuilder` |
| `src/merge/merger.py` | 合并服务调用 `DatasetMerger` |

### 7.2 适配层

在 `backend/services/pipeline_runner.py` 中封装：

```python
class PipelineRunner:
    """对 FastAPI BackgroundTasks 暴露的 Pipeline 封装"""

    def run_job(job_id: str, dataset_id: str, pool_name: str, phase: str):
        # 1. 加载 dataset 和 config
        # 2. 调用 PoolPipeline 对应方法
        # 3. 通过 WebSocketManager 推送进度
        # 4. 更新 Job 数据库状态
```

---

## 8. 目录结构

```
AutoVD/
├── backend/
│   ├── main.py                  # FastAPI 入口，路由注册
│   ├── api/
│   │   ├── datasets.py          # 数据集 CRUD
│   │   ├── jobs.py              # 任务管理
│   │   ├── pools.py             # 池管理
│   │   ├── upload.py             # 文件上传
│   │   └── ws.py                # WebSocket 路由
│   ├── core/
│   │   ├── database.py          # SQLAlchemy 配置
│   │   ├── models.py             # Dataset, Job, Pool ORM 模型
│   │   ├── ws_manager.py         # WebSocket 连接管理器（单例）
│   │   └── config.py             # 系统配置加载
│   ├── services/
│   │   ├── pipeline_runner.py   # Pipeline Worker 封装
│   │   └── file_manager.py       # 文件上传/删除
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── pages/                # 页面组件
│   │   ├── components/            # 通用组件（表格、卡片、进度条）
│   │   ├── hooks/
│   │   │   ├── useWebSocket.ts    # WebSocket 连接 Hook
│   │   │   ├── useJob.ts          # 任务状态 Hook
│   │   │   └── useDataset.ts      # 数据集 Hook
│   │   ├── stores/
│   │   │   └── appStore.ts        # Zustand 全局状态
│   │   ├── api/
│   │   │   └── client.ts          # Axios 实例 + API 方法
│   │   └── types/
│   │       └── index.ts           # TypeScript 类型定义
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
│
├── data_pool/                     # 现有 data_pool_system（只读复用）
│
├── docs/
│   └── specs/
│       └── 2026-03-20-autovd-design.md
│
└── docker-compose.yml              # 可选：一键部署
```

---

## 9. 部署方式

支持三种部署模式（后续选定）：

- **纯本地**：直接运行 `uvicorn backend.main:app`
- **云服务器**：Nginx 反向代理 + systemd 服务
- **Docker Compose**：`docker-compose up` 一键启动前后端 + SQLite

---

## 10. 验收标准

| 功能 | 验收条件 |
|------|---------|
| 数据集上传 | 支持拖拽上传 COCO/VOC/YOLO/Labelme，自动检测格式 |
| Pipeline 执行 | 后台任务执行，可取消，状态持久化 |
| 实时进度 | WebSocket 推送，进度条实时更新 |
| 分布报告 | HTML 报告展示类别分布、图片尺寸、split 统计 |
| 跨池合并 | 选择多个池，一键合并，生成 merged_data.yaml |
| 并发控制 | 同一池同时只能有一个任务运行 |

---

*文档版本: v1.0 | 最后更新: 2026-03-20*

# AutoVD - 自动化视觉数据管理平台

> 基于 FastAPI + React 的数据集管理与处理系统，支持 YOLO/COCO/VOC 等格式转换、质量过滤、pHash 去重等功能。

## 功能特性

- **数据集管理** - 上传、预览、删除数据集（COCO/VOC/YOLO/Labelme）
- **格式转换** - 自动转换为统一 YOLO 格式
- **质量过滤** - 分辨率、模糊度、亮度检测
- **pHash 去重** - 感知哈希相似图片检测
- **类别池管理** - 按类别独立管理数据
- **数据合并导出** - 跨池合并、train/val/test 拆分

## 环境要求

- Python 3.11+
- Node.js 18+
- uv (Python 包管理器)

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/sunhuiowo/AutoVD.git
cd AutoVD
```

### 2. 环境搭建

**后端 (uv sync)**:
```bash
uv sync
```

**前端**:
```bash
cd frontend
npm install
```

### 3. 启动服务

**后端**:
```bash
uv run uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**前端** (新终端):
```bash
cd frontend
npm run dev
```

访问 `http://localhost:5173`

## Docker 部署

```bash
docker-compose up --build
```

访问 `http://localhost:5173` | API: `http://localhost:8000`

## 项目结构

```
├── backend/              # FastAPI 后端
│   ├── main.py         # 应用入口
│   ├── routers/        # API 路由
│   ├── services/      # 业务逻辑
│   ├── pipeline/      # 数据处理管道
│   └── converters/    # 格式转换
├── frontend/           # React + Vite 前端
│   └── src/
│       ├── pages/     # 页面组件
│       ├── components/ # UI 组件
│       └── api/      # API 客户端
├── config.yaml         # 配置文件
└── pyproject.toml     # Python 依赖
```

## 配置

复制 `.env.example` 到 `.env` 并修改：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATA_ROOT` | `./data` | 数据根目录 |
| `BACKEND_PORT` | `8000` | 后端端口 |

## API 文档

启动后访问 `http://localhost:8000/docs` 查看 Swagger 文档。

## License

MIT

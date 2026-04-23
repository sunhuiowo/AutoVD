import sys
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("datapool.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("datapool")

sys.path.insert(0, str(Path(__file__).parent))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from core.config import settings
from routers import datasets, pools, convert

app = FastAPI(title=settings.PROJECT_NAME, version=settings.VERSION)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"--> {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"<-- {request.method} {request.url.path} [{response.status_code}]")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(datasets.router, prefix=settings.API_PREFIX)
app.include_router(pools.router, prefix=settings.API_PREFIX)
app.include_router(convert.router, prefix=settings.API_PREFIX)

# Mount static files for pool images (must match pool_manager's pools_dir)
from pipeline.utils.config import load_config
PROJECT_ROOT = Path(__file__).parent.parent
config = load_config(str(PROJECT_ROOT / "config.yaml"))
pools_images_dir = (PROJECT_ROOT / config["data_root"]).resolve()
pools_images_dir.mkdir(parents=True, exist_ok=True)
app.mount("/pool-images", StaticFiles(directory=str(pools_images_dir)), name="pool_images")

# Also mount datasets directory for dataset preview
datasets_dir = settings.DATASETS_ROOT.resolve()
app.mount("/dataset-images", StaticFiles(directory=str(datasets_dir)), name="dataset_images")


@app.middleware("http")
async def cache_static_files(request: Request, call_next):
    response = await call_next(request)
    # Cache pool images for 1 hour, ETag/Cache-Control handled by StaticFiles
    if request.url.path.startswith("/pool-images"):
        response.headers.setdefault("Cache-Control", "public, max-age=3600")
    return response


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.VERSION}

import os
from pathlib import Path

class Settings:
    PROJECT_NAME: str = "Data Pool System"
    VERSION: str = "0.1.0"
    API_PREFIX: str = "/api"

    BASE_DIR: Path = Path(__file__).parent.parent
    DATA_ROOT: Path = Path(os.getenv("DATA_ROOT", str(BASE_DIR / "data")))
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
    DATASETS_ROOT: Path = Path(os.getenv("DATASETS_ROOT", str(BASE_DIR.parent / "datasets")))

    DATA_ROOT.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(exist_ok=True)
    DATASETS_ROOT.mkdir(exist_ok=True)

    CORS_ORIGINS: list = ["*"]

settings = Settings()

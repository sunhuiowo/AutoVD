"""Pytest 共享夹具"""
import sys
import pytest
from pathlib import Path

# 确保 backend/pipeline 在 import 路径中
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from tests.fixtures.make_fixtures import (
    make_yolo_fixture, make_coco_fixture,
    make_voc_fixture, make_labelme_fixture,
    make_duplicate_fixture,
)
from pipeline.utils.config import _DEFAULT_CONFIG
import copy


@pytest.fixture(scope="session")
def base_config(tmp_path_factory):
    """会话级基础配置（使用临时目录）"""
    tmp = tmp_path_factory.mktemp("data_pool")
    cfg = copy.deepcopy(_DEFAULT_CONFIG)
    cfg["data_root"] = str(tmp)
    cfg["concurrency"]["max_workers"] = 2   # 测试时限制并发
    cfg["filter"]["min_width"] = 100        # 降低阈值适配测试图片
    cfg["filter"]["min_height"] = 100
    cfg["filter"]["blur_threshold"] = 10
    cfg["split"]["train_ratio"] = 0.7
    cfg["split"]["val_ratio"] = 0.2
    cfg["split"]["test_ratio"] = 0.1
    return cfg


@pytest.fixture(scope="session")
def fixture_root(tmp_path_factory):
    return tmp_path_factory.mktemp("fixtures")


@pytest.fixture(scope="session")
def yolo_ds(fixture_root):
    return make_yolo_fixture(fixture_root, n=20, classes=["fire", "smoke"])


@pytest.fixture(scope="session")
def coco_ds(fixture_root):
    return make_coco_fixture(fixture_root, n=20, classes=["fire", "smoke"])


@pytest.fixture(scope="session")
def voc_ds(fixture_root):
    return make_voc_fixture(fixture_root, n=20, classes=["fire", "smoke"])


@pytest.fixture(scope="session")
def labelme_ds(fixture_root):
    return make_labelme_fixture(fixture_root, n=20, classes=["fire", "smoke"])


@pytest.fixture(scope="session")
def dedup_ds(fixture_root):
    return make_duplicate_fixture(fixture_root)

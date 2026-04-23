from .base import BaseConverter, Annotation, BoundingBox
from .yolo import YOLOConverter
from .voc import VOCConverter
from .coco import COCOConverter

CONVERTER_MAP = {
    "yolo": YOLOConverter,
    "voc": VOCConverter,
    "coco": COCOConverter,
}

def get_converter(fmt: str) -> BaseConverter:
    fmt = fmt.lower()
    converter_cls = CONVERTER_MAP.get(fmt)
    if not converter_cls:
        raise ValueError(f"Unsupported format: {fmt}")
    return converter_cls()

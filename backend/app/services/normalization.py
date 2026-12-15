from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _first(d: dict, keys: list[str], default=None):
    for key in keys:
        if key in d:
            return d[key]
    return default


def _bbox(value: Any, bbox_format: str | None = None) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None

    nums = [float(x) for x in value]

    if bbox_format in {"xyxy", "x1y1x2y2"}:
        x1, y1, x2, y2 = nums
        return [x1, y1, max(0.0, x2 - x1), max(0.0, y2 - y1)]

    # Default canonical format is xywh.
    return nums


def normalize_annotation_object(obj: dict, default_item_id: str) -> dict:
    item_id = str(_first(
        obj,
        ["item_id", "image_id", "frame_id", "frame", "id", "filename", "file_name"],
        default_item_id,
    ))

    frame_type = _first(obj, ["frame_type", "frame_phase", "phase", "event", "frame_label", "frame_category", "type"], None)
    annotations = _first(obj, ["annotations", "detections", "objects", "labels"], [])

    if isinstance(annotations, dict):
        annotations = [annotations]

    normalized = []
    for idx, ann in enumerate(annotations or []):
        if not isinstance(ann, dict):
            continue

        label = _first(
            ann,
            ["label", "class_name", "class", "category", "category_name", "name"],
            "unknown",
        )

        box = _first(ann, ["bbox", "box", "bounding_box", "boundingBox"])
        if box is None and all(k in ann for k in ["x", "y", "width", "height"]):
            box = [ann["x"], ann["y"], ann["width"], ann["height"]]

        fmt = ann.get("bbox_format", obj.get("bbox_format"))
        bbox = _bbox(box, fmt) if box is not None else None

        confidence = _first(ann, ["confidence", "score", "probability"], None)
        keypoints = _first(ann, ["keypoints", "points"], None)
        ann_frame = _first(ann, ["frame_type", "frame_phase", "phase", "event", "frame_label", "frame_category", "type"], frame_type)

        normalized.append({
            "annotation_id": str(ann.get("annotation_id", ann.get("id", idx))),
            "label": str(label),
            "bbox": bbox,
            "confidence": float(confidence) if confidence is not None else None,
            "keypoints": keypoints,
            "frame_type": ann_frame,
        })

    return {"item_id": item_id, "frame_type": frame_type, "annotations": normalized}


def normalize_json(data: Any) -> list[dict]:
    if isinstance(data, dict):
        if "items" in data and isinstance(data["items"], list):
            raw_items = data["items"]
        elif "frames" in data and isinstance(data["frames"], list):
            raw_items = data["frames"]
        elif "images" in data and isinstance(data["images"], list):
            raw_items = data["images"]
        else:
            raw_items = [data]
    elif isinstance(data, list):
        raw_items = data
    else:
        raise ValueError("JSON root must be an object or array")

    result = []
    for idx, obj in enumerate(raw_items):
        if isinstance(obj, dict):
            result.append(normalize_annotation_object(obj, str(idx)))

    if not result:
        raise ValueError("No annotation items found")

    return result


def load_and_normalize(path: str | Path) -> list[dict]:
    from app.services.mvm_benchmark import load_json_robust
    data = load_json_robust(path)
    return normalize_json(data)

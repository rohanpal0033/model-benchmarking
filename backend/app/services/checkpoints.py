from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import torch


def _safe_scalar(value: Any):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)) and len(value) <= 32:
        return [_safe_scalar(v) for v in value]
    if isinstance(value, dict) and len(value) <= 64:
        return {str(k): _safe_scalar(v) for k, v in value.items() if isinstance(k, (str, int, float))}
    return None


def _find_state_dict(obj: Any) -> dict | None:
    if isinstance(obj, dict):
        # Common checkpoint layouts.
        for key in ("state_dict", "model_state_dict", "ema_state_dict", "weights"):
            candidate = obj.get(key)
            if isinstance(candidate, dict) and candidate and all(torch.is_tensor(v) for v in candidate.values()):
                return candidate
        if obj and all(isinstance(k, str) and torch.is_tensor(v) for k, v in obj.items()):
            return obj
        for value in obj.values():
            found = _find_state_dict(value)
            if found:
                return found
    return None


def _checkpoint_metadata(data: Any, state_dict: dict, file_size: int, sha256: str) -> dict:
    total = 0
    trainable = 0
    tensor_count = 0
    shapes: dict[str, list[int]] = {}
    dtypes: dict[str, int] = {}
    for name, tensor in state_dict.items():
        if not torch.is_tensor(tensor):
            continue
        tensor_count += 1
        total += int(tensor.numel())
        shapes[str(name)] = list(tensor.shape)
        dtypes[str(tensor.dtype)] = dtypes.get(str(tensor.dtype), 0) + 1

    # State dict tensors are the safe source of truth for parameter count.
    # A checkpoint may also carry an explicit model parameter count.
    explicit_total = None
    if isinstance(data, dict):
        for key in ("total_params", "num_parameters", "n_params", "parameters"):
            value = data.get(key)
            if isinstance(value, int):
                explicit_total = value
                break

    metadata_keys = list(data.keys())[:100] if isinstance(data, dict) else []
    epoch = data.get("epoch") if isinstance(data, dict) else None
    step = data.get("step", data.get("global_step")) if isinstance(data, dict) else None
    framework = data.get("framework") if isinstance(data, dict) else None
    architecture = data.get("architecture", data.get("model_name")) if isinstance(data, dict) else None
    input_size = data.get("imgsz", data.get("input_size")) if isinstance(data, dict) else None
    classes = data.get("nc", data.get("num_classes")) if isinstance(data, dict) else None

    return {
        "checkpoint_type": type(data).__name__,
        "framework": framework or "PyTorch",
        "architecture": architecture or "Not available in checkpoint",
        "total_parameters": int(explicit_total or total),
        "state_dict_parameters": total,
        "trainable_parameters": trainable if trainable else None,
        "non_trainable_parameters": None,
        "tensor_count": tensor_count,
        "checkpoint_size_bytes": file_size,
        "checkpoint_size_mb": round(file_size / (1024 * 1024), 3),
        "sha256": sha256,
        "epoch": _safe_scalar(epoch),
        "step": _safe_scalar(step),
        "input_size": _safe_scalar(input_size),
        "num_classes": _safe_scalar(classes),
        "optimizer_present": isinstance(data, dict) and any(k in data for k in ("optimizer", "optimizer_state_dict")),
        "scheduler_present": isinstance(data, dict) and any(k in data for k in ("scheduler", "scheduler_state_dict")),
        "metadata_keys": [str(k) for k in metadata_keys],
        "parameter_shapes": shapes,
        "dtype_counts": dtypes,
    }


def inspect_checkpoint(path: str | Path) -> dict:
    path = Path(path)
    raw = path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        data = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as exc:
        raise ValueError(f"Checkpoint could not be safely read: {exc}") from exc
    state_dict = _find_state_dict(data)
    if not state_dict:
        raise ValueError("No tensor state_dict was found in this .pth checkpoint")
    return _checkpoint_metadata(data, state_dict, len(raw), sha256)


def compare_checkpoints(checkpoints: list[dict]) -> dict:
    if len(checkpoints) < 2:
        raise ValueError("Model vs Model requires at least 2 .pth checkpoints")

    pairs = []
    for i in range(len(checkpoints)):
        for j in range(i + 1, len(checkpoints)):
            a, b = checkpoints[i], checkpoints[j]
            pa, pb = int(a["metadata"]["total_parameters"]), int(b["metadata"]["total_parameters"])
            sa, sb = a["metadata"]["parameter_shapes"], b["metadata"]["parameter_shapes"]
            common = set(sa) & set(sb)
            compatible = sum(1 for k in common if sa[k] == sb[k])
            union = set(sa) | set(sb)
            shape_consistency = compatible / len(union) if union else None
            pairs.append({
                "model_a": a["name"],
                "model_b": b["name"],
                "parameter_difference": abs(pa - pb),
                "parameter_difference_pct_of_a": round(abs(pa - pb) / pa * 100, 3) if pa else None,
                "shared_tensors": len(common),
                "shape_compatible_tensors": compatible,
                "structural_consistency": shape_consistency,
                "checkpoint_size_difference_mb": round(abs(a["metadata"]["checkpoint_size_mb"] - b["metadata"]["checkpoint_size_mb"]), 3),
            })

    return {
        "report_kind": "model_vs_model_checkpoint",
        "models": checkpoints,
        "model_count": len(checkpoints),
        "reference_model": checkpoints[0]["name"],
        "pairwise": pairs,
        "detection_metrics": {
            "model_vs_model_consistency": None,
            "frame_difference": None,
            "missing_events": None,
            "release": None,
            "pitching": None,
            "impact": None,
            "availability_note": "Detection/event metrics require model inference outputs on the same dataset. A .pth checkpoint alone contains weights, not predicted Release/Pitching/Impact frames.",
        },
        "checkpoint_metrics_note": "The checkpoint comparison reports structural/parameter metrics only and does not claim detection accuracy.",
    }

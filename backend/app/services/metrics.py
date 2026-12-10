from __future__ import annotations
from typing import Any
import numpy as np
from sklearn.metrics import cohen_kappa_score
from statsmodels.stats.inter_rater import fleiss_kappa
import krippendorff

FRAME_ALIASES = {
    "release": {"release", "release_frame", "delivery", "delivery_frame"},
    "pitching": {"pitching", "pitching_frame", "pitch", "pitch_frame"},
    "impact": {"impact", "impact_frame", "bat_impact", "contact", "contact_frame"},
}


def canonical_frame(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    for name, aliases in FRAME_ALIASES.items():
        if s in aliases or any(a in s for a in aliases):
            return name
    return None


def item_frame(item: dict) -> str | None:
    for key in ("frame_type", "frame_phase", "phase", "event", "frame_label", "frame_category", "type"):
        v = canonical_frame(item.get(key))
        if v:
            return v
    for ann in item.get("annotations", []):
        v = canonical_frame(ann.get("frame_type"))
        if v:
            return v
    iid = str(item.get("item_id", ""))
    return canonical_frame(iid)


def filter_frame(items: list[dict], frame: str) -> list[dict]:
    return [x for x in items if item_frame(x) == frame]


def iou_xywh(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != 4 or len(b) != 4:
        return 0.0
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    ax2, ay2 = ax + max(0, aw), ay + max(0, ah)
    bx2, by2 = bx + max(0, bw), by + max(0, bh)
    ix1, iy1, ix2, iy2 = max(ax, bx), max(ay, by), min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    union = max(0.0, aw) * max(0.0, ah) + max(0.0, bw) * max(0.0, bh) - inter
    return inter / union if union else 0.0


def greedy_match(predictions: list[dict], references: list[dict], iou_threshold: float = 0.5):
    candidates = []
    for pi, pred in enumerate(predictions):
        for ri, ref in enumerate(references):
            if pred.get("label") != ref.get("label"):
                continue
            score = iou_xywh(pred.get("bbox"), ref.get("bbox"))
            if score >= iou_threshold:
                candidates.append((score, pi, ri))
    candidates.sort(reverse=True)
    used_p, used_r, matches = set(), set(), []
    for score, pi, ri in candidates:
        if pi in used_p or ri in used_r:
            continue
        used_p.add(pi); used_r.add(ri); matches.append((pi, ri, score))
    return matches, [i for i in range(len(predictions)) if i not in used_p], [i for i in range(len(references)) if i not in used_r]


def detection_metrics(pred_items: list[dict], ref_items: list[dict], iou_threshold: float = 0.5, overlap_only: bool = False) -> dict:
    pred_map = {str(x["item_id"]): x.get("annotations", []) for x in pred_items}
    ref_map = {str(x["item_id"]): x.get("annotations", []) for x in ref_items}
    pred_ids, ref_ids = set(pred_map), set(ref_map)
    ids = sorted(pred_ids & ref_ids) if overlap_only else sorted(pred_ids | ref_ids)
    tp = fp = fn = 0; ious = []
    for item_id in ids:
        matches, unmatched_p, unmatched_r = greedy_match(pred_map.get(item_id, []), ref_map.get(item_id, []), iou_threshold)
        tp += len(matches); fp += len(unmatched_p); fn += len(unmatched_r); ious.extend(s for _, _, s in matches)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1,
        "mean_iou": float(np.mean(ious)) if ious else 0.0, "matched_count": len(ious),
        "compared_items": len(ids), "pred_items": len(pred_ids), "reference_items": len(ref_ids),
        "missing_from_prediction": len(ref_ids - pred_ids), "missing_from_reference": len(pred_ids - ref_ids),
        "overlap_only": overlap_only,
    }


def _item_label_signature(item: dict) -> str:
    return "|".join(sorted(str(a.get("label", "unknown")) for a in item.get("annotations", []))) or "__empty__"


def categorical_agreement(items_a: list[dict], items_b: list[dict]) -> dict:
    amap = {str(x["item_id"]): _item_label_signature(x) for x in items_a}
    bmap = {str(x["item_id"]): _item_label_signature(x) for x in items_b}
    ids = sorted(set(amap) & set(bmap))
    if not ids:
        return {"cohen_kappa": None, "items": 0, "warning": "No overlapping clip IDs"}
    a, b = [amap[i] for i in ids], [bmap[i] for i in ids]
    labels = sorted(set(a) | set(b))
    kappa = 1.0 if len(labels) <= 1 else float(cohen_kappa_score(a, b, labels=labels))
    return {"cohen_kappa": kappa, "items": len(ids)}


def _common_maps(all_items: list[list[dict]]):
    maps = [{str(x["item_id"]): _item_label_signature(x) for x in items} for items in all_items]
    ids = sorted(set.intersection(*(set(m.keys()) for m in maps))) if maps else []
    return maps, ids


def fleiss_kappa_from_annotations(all_items: list[list[dict]]) -> float | None:
    if len(all_items) < 2: return None
    maps, ids = _common_maps(all_items)
    if not ids: return None
    categories = sorted(set(m[i] for m in maps for i in ids))
    matrix = []
    for item_id in ids:
        counts = [0] * len(categories)
        for m in maps: counts[categories.index(m[item_id])] += 1
        matrix.append(counts)
    try:
        value = float(fleiss_kappa(np.asarray(matrix), method="fleiss"))
        return 1.0 if np.isnan(value) and all(max(row) == sum(row) for row in matrix) else value
    except Exception:
        return None


def krippendorff_alpha_from_annotations(all_items: list[list[dict]]) -> float | None:
    if len(all_items) < 2: return None
    maps, ids = _common_maps(all_items)
    if not ids: return None
    reliability_data = [[m[i] for m in maps] for i in ids]
    try:
        value = float(krippendorff.alpha(reliability_data=reliability_data, level_of_measurement="nominal"))
        return 1.0 if np.isnan(value) and all(len(set(row)) <= 1 for row in reliability_data) else value
    except Exception:
        return None


def standard_iaa(all_items: list[list[dict]]) -> dict:
    """Standard categorical IAA reporting: Cohen for exactly 2 raters, Fleiss for 3+, and Krippendorff alpha for all >=2."""
    if len(all_items) < 2:
        raise ValueError("At least two raters are required")
    result = {
        "primary_method": "cohen_kappa" if len(all_items) == 2 else "fleiss_kappa",
        "cohen_kappa": categorical_agreement(all_items[0], all_items[1]).get("cohen_kappa") if len(all_items) == 2 else None,
        "fleiss_kappa": fleiss_kappa_from_annotations(all_items) if len(all_items) >= 3 else None,
        "krippendorff_alpha_nominal": krippendorff_alpha_from_annotations(all_items),
        "rater_count": len(all_items),
    }
    return result


def frame_metrics_pairwise(items_a: list[dict], items_b: list[dict], threshold: float, overlap_only: bool = True) -> dict:
    return {frame: detection_metrics(filter_frame(items_a, frame), filter_frame(items_b, frame), threshold, overlap_only) for frame in ("release", "pitching", "impact")}


def frame_coverage(items: list[dict]) -> dict:
    counts = {f: len(filter_frame(items, f)) for f in ("release", "pitching", "impact")}
    return counts


def majority_consensus(all_items: list[list[dict]]) -> dict[str, Any]:
    maps, ids = _common_maps(all_items)
    consensus = {}
    for item_id in ids:
        values = [m[item_id] for m in maps]
        counts = {v: values.count(v) for v in set(values)}
        winner = max(counts, key=counts.get)
        consensus[item_id] = {"label_signature": winner, "votes": counts[winner], "rater_count": len(values), "confidence": counts[winner] / len(values)}
    return {"items": consensus, "compared_clip_count": len(ids), "rater_count": len(all_items)}

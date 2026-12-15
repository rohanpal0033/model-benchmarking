from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import statistics

from app.services.mvm_benchmark import (
    EVENTS,
    ball,
    ball_placement_stats,
    event,
    events,
    load_json_robust,
    points,
    sid,
)


def extract_clip_source_id(obj: dict, filename: str = "") -> str:
    """Resolve canonical clip source ID from JSON metadata or filename."""
    candidates = [obj]
    for key in ("gt", "ground_truth", "metadata", "meta"):
        val = obj.get(key)
        if isinstance(val, dict):
            candidates.append(val)
    for item in candidates:
        for key in ("source_id", "video_name", "video", "input_file", "filename", "file_name"):
            val = item.get(key)
            if val:
                return sid(str(val))
    stem = Path(filename).stem if filename else "clip"
    cleaned = re.sub(r"(_annotation|_ground_truth|_gt|_annotator_?\d+|_human_?\d+)$", "", stem, flags=re.IGNORECASE)
    return cleaned or stem


def load_cricket_clips(paths: list[str | Path]) -> dict[str, dict]:
    """Load a list of JSON files (or multi-clip JSON dict/list) keyed by canonical source_id."""
    clips: dict[str, dict] = {}
    for raw_path in paths:
        p = Path(raw_path)
        data = load_json_robust(p)
        if not isinstance(data, dict):
            continue
        # Single-clip JSON (standard clip_001.json or prediction JSON)
        if any(k in data for k in ("annotations", "ball_detections", "detections", "pitching_frame", "impact_frame", "release_frame", "gt", "pitch_impact_predictions")):
            obj = {**data, **data["gt"]} if isinstance(data.get("gt"), dict) else data
            key = extract_clip_source_id(obj, p.name)
            clips[key] = obj
            continue
        # Multi-clip wrapper {"clips": [...]} or {"items": [...]}
        for list_key in ("clips", "items"):
            rows = data.get(list_key)
            if isinstance(rows, list):
                for idx, entry in enumerate(rows):
                    if isinstance(entry, dict):
                        key = extract_clip_source_id(entry, f"{p.stem}_{idx}")
                        clips[key] = entry
    return clips


def is_cricket_clip_json(path: str | Path) -> bool:
    """Detect whether a file uses cricket clip schema rather than legacy COCO items-only schema."""
    try:
        data = load_json_robust(path)
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    cricket_keys = {
        "ball_detections", "resolution", "release_frame", "pitching_frame",
        "pitch_frame", "impact_frame", "pitch_impact_predictions", "gt",
    }
    if any(k in data for k in cricket_keys):
        return True
    anns = data.get("annotations")
    if isinstance(anns, list) and anns and isinstance(anns[0], dict):
        return any(k in anns[0] for k in ("Ball", "ball", "Frame", "frame"))
    return False


def _evaluate_one_annotator(
    name: str,
    gt_by_sid: dict[str, dict],
    ann_by_sid: dict[str, dict],
    point_tolerance: float,
) -> dict:
    clip_ids = sorted(gt_by_sid.keys())
    ball_rows = []
    placement_rows = []
    ball_mistakes = []

    for s in clip_ids:
        gt_obj = gt_by_sid[s]
        ann_obj = ann_by_sid.get(s, {})
        gt_pts = points(gt_obj)
        ann_pts = points(ann_obj, fallback_resolution=gt_obj.get("resolution"))
        if gt_pts or ann_pts:
            ball_rows.append(ball(ann_pts, gt_pts, point_tolerance))
            pl = ball_placement_stats(ann_pts, gt_pts, point_tolerance, source_id=s)
            placement_rows.append(pl)
            ball_mistakes.extend(pl["mistakes"])

    avg = lambda k: statistics.mean([x[k] for x in ball_rows if x.get(k) is not None]) if any(x.get(k) is not None for x in ball_rows) else None
    sum_pl = lambda k: sum(x[k] for x in placement_rows)
    gt_ball_total = sum_pl("gt_ball_frames")
    pred_ball_total = sum_pl("pred_ball_frames")
    c_cnt, e_cnt, o_cnt, m_cnt = sum_pl("center_count"), sum_pl("edge_count"), sum_pl("outside_count"), sum_pl("missed_count")

    ev = {e: events(ann_by_sid, gt_by_sid, e) for e in EVENTS}
    disagreements = [d for e in EVENTS for d in ev[e]["disagreements"]]

    center_rate = (c_cnt / gt_ball_total) if gt_ball_total else None
    edge_rate = (e_cnt / gt_ball_total) if gt_ball_total else None
    outside_rate = (o_cnt / pred_ball_total) if pred_ball_total else 0.0
    within_ball_rate = ((c_cnt + e_cnt) / gt_ball_total) if gt_ball_total else None

    score_parts = [avg(k) for k in ("precision", "recall", "f1")]
    if center_rate is not None:
        score_parts.append(center_rate)
    for e in EVENTS:
        if ev[e]["exact_frame_agreement"] is not None:
            score_parts.append(ev[e]["exact_frame_agreement"])
    available = [x for x in score_parts if x is not None]
    overall_score = statistics.mean(available) if available else 0.0

    ball_mistakes.sort(key=lambda m: (0 if m["placement"] == "outside" else 1, -m["error_px"]))

    return {
        "annotator": name,
        "clips_evaluated": len(clip_ids),
        "clips_submitted": sum(1 for s in clip_ids if s in ann_by_sid),
        "missing_clips": [s for s in clip_ids if s not in ann_by_sid],
        "ball_detection": {
            "precision": avg("precision"),
            "recall": avg("recall"),
            "f1": avg("f1"),
            "mean_center_error_px": avg("mean_center_error_px"),
            "center_rate": center_rate,
            "edge_rate": edge_rate,
            "outside_rate": outside_rate,
            "within_ball_rate": within_ball_rate,
        },
        "ball_placement": {
            "center_px_threshold": 5.0,
            "edge_px_threshold": 15.0,
            "gt_ball_frames": gt_ball_total,
            "pred_ball_frames": pred_ball_total,
            "center_count": c_cnt,
            "edge_count": e_cnt,
            "outside_count": o_cnt,
            "missed_count": m_cnt,
            "center_rate": center_rate,
            "edge_rate": edge_rate,
            "outside_rate": outside_rate,
            "within_ball_rate": within_ball_rate,
        },
        "ball_mistakes": ball_mistakes[:150],
        "events": ev,
        "disagreements": disagreements,
        "overall_score": overall_score,
    }


def _build_event_consensus(gt_by_sid: dict[str, dict], annotators_by_sid: dict[str, dict[str, dict]]) -> list[dict]:
    rows = []
    names = list(annotators_by_sid.keys())
    for s in sorted(gt_by_sid.keys()):
        g = gt_by_sid[s]
        for e in EVENTS:
            gv = event(g, e)
            per_ann = {}
            votes = []
            for name in names:
                pv = event(annotators_by_sid[name].get(s, {}), e)
                if pv is not None:
                    votes.append(pv)
                if gv is None:
                    status = "no_gt" if pv is None else "annotated_without_gt"
                    delta = None
                elif pv is None:
                    status = "missed"
                    delta = None
                else:
                    delta = pv - gv
                    status = "exact" if delta == 0 else ("within_2f" if abs(delta) <= 2 else "mistake")
                per_ann[name] = {"frame": pv, "delta_frames": delta, "status": status}

            if gv is None and not votes:
                continue

            majority_frame = None
            majority_count = 0
            if votes:
                counts = Counter(votes)
                majority_frame, majority_count = counts.most_common(1)[0]

            accurate = [n for n, info in per_ann.items() if info["status"] == "exact"]
            mistakes = [
                {"annotator": n, "frame": info["frame"], "delta_frames": info["delta_frames"], "status": info["status"]}
                for n, info in per_ann.items()
                if info["status"] not in ("exact", "no_gt")
            ]
            rows.append({
                "source_id": s,
                "event": e,
                "ground_truth": gv,
                "majority_frame": majority_frame,
                "majority_count": majority_count,
                "rater_count": len(names),
                "annotators": per_ann,
                "accurate_annotators": accurate,
                "mistake_annotators": mistakes,
            })
    return rows


def evaluate_human_vs_ground_truth(
    gt_by_sid: dict[str, dict],
    annotators_by_sid: dict[str, dict[str, dict]],
    point_tolerance: float = 20.0,
) -> dict:
    """Rank 2+ human annotators against Ground Truth across events and ball center accuracy."""
    if len(annotators_by_sid) < 2:
        raise ValueError("Human vs Human requires at least 2 human annotators")
    if not gt_by_sid:
        raise ValueError("Ground Truth JSON data is required for Human vs Human accuracy evaluation")

    results = [
        _evaluate_one_annotator(name, gt_by_sid, clips, point_tolerance)
        for name, clips in annotators_by_sid.items()
    ]
    ranked = sorted(results, key=lambda x: x["overall_score"], reverse=True)
    for idx, r in enumerate(ranked, 1):
        r["rank"] = idx

    best = ranked[0] if ranked else {}
    event_consensus = _build_event_consensus(gt_by_sid, annotators_by_sid)
    consensus_exact = sum(
        1 for row in event_consensus
        if row["ground_truth"] is not None and row["majority_frame"] == row["ground_truth"]
    )
    gt_event_total = sum(1 for row in event_consensus if row["ground_truth"] is not None)

    return {
        "report_kind": "human_vs_human_ground_truth",
        "annotator_count": len(ranked),
        "benchmark": {
            "evaluated_clips": len(gt_by_sid),
            "ground_truth_source": "Uploaded Human Ground Truth JSON",
            "point_tolerance_px": point_tolerance,
            "center_px_threshold": 5.0,
            "edge_px_threshold": 15.0,
            "events": list(EVENTS),
            "ranking_method": "Mean of Ball Precision, Recall, F1, Ball Center Accuracy (<=5 px), and exact Release/Pitching/Impact frame agreement.",
        },
        "annotators": ranked,
        "best_annotator": best,
        "event_consensus": event_consensus,
        "consensus_summary": {
            "total_gt_events": gt_event_total,
            "majority_matched_gt": consensus_exact,
            "majority_accuracy": (consensus_exact / gt_event_total) if gt_event_total else None,
        },
        "ground_truth": {"status": "validated", "clip_count": len(gt_by_sid)},
    }

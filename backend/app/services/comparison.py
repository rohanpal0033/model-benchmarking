from __future__ import annotations
from itertools import combinations
from app.services.metrics import detection_metrics, frame_metrics_pairwise, standard_iaa, majority_consensus, frame_coverage, filter_frame


def human_vs_human(all_annotations: list[list[dict]], iou_threshold: float, names: list[str] | None = None) -> dict:
    if len(all_annotations) < 2: raise ValueError("Human vs Human requires at least 2 annotators")
    names = names or [f"Annotator {i+1}" for i in range(len(all_annotations))]
    pairwise = []
    for i, j in combinations(range(len(all_annotations)), 2):
        primary_a = sum((filter_frame(all_annotations[i], f) for f in ("release", "pitching", "impact")), [])
        primary_b = sum((filter_frame(all_annotations[j], f) for f in ("release", "pitching", "impact")), [])
        det = detection_metrics(primary_a, primary_b, iou_threshold, overlap_only=True)
        pairwise.append({"rater_a": names[i], "rater_b": names[j], **det, "primary_frame_metrics": frame_metrics_pairwise(all_annotations[i], all_annotations[j], iou_threshold, True), "all_frame_metrics": detection_metrics(all_annotations[i], all_annotations[j], iou_threshold, True)})
    avg = lambda key: float(sum(x[key] for x in pairwise) / len(pairwise)) if pairwise else None
    return {
        "methodology": {"iaa_standard": standard_iaa(all_annotations), "detection_matching": "label-constrained greedy IoU matching", "iou_threshold": iou_threshold, "primary_frames": ["release", "pitching", "impact"]},
        "overall": {"mean_precision": avg("precision"), "mean_recall": avg("recall"), "mean_f1": avg("f1"), "mean_iou": avg("mean_iou"), "number_of_raters": len(all_annotations), "compared_clip_count": majority_consensus(all_annotations)["compared_clip_count"]},
        "pairwise": pairwise,
        "consensus": majority_consensus(all_annotations),
        "frame_coverage": {names[i]: frame_coverage(all_annotations[i]) for i in range(len(all_annotations))},
    }


def model_vs_human(model_items: list[dict], human_items: list[list[dict]], iou_threshold: float, model_name: str = "Model", human_names: list[str] | None = None) -> dict:
    if not human_items: raise ValueError("At least one human annotator is required")
    human_names = human_names or [f"Annotator {i+1}" for i in range(len(human_items))]
    per_human = []
    for idx, human in enumerate(human_items):
        primary_model = sum((filter_frame(model_items, f) for f in ("release", "pitching", "impact")), [])
        primary_human = sum((filter_frame(human, f) for f in ("release", "pitching", "impact")), [])
        m = detection_metrics(primary_model, primary_human, iou_threshold, overlap_only=False)
        m["human"] = human_names[idx]
        m["primary_frame_metrics"] = frame_metrics_pairwise(model_items, human, iou_threshold, False)
        m["all_frame_metrics"] = detection_metrics(model_items, human, iou_threshold, False)
        per_human.append(m)
    mean = lambda key: float(sum(x[key] for x in per_human) / len(per_human)) if per_human else 0.0
    ceiling = human_vs_human(human_items, iou_threshold, human_names)["overall"] if len(human_items) >= 2 else None
    return {"methodology": {"reference": "each human annotator", "model": model_name, "iou_threshold": iou_threshold, "primary_frames": ["release", "pitching", "impact"]}, "per_human": per_human, "overall": {"mean_precision": mean("precision"), "mean_recall": mean("recall"), "mean_f1": mean("f1"), "mean_iou": mean("mean_iou"), "human_count": len(human_items), "human_ceiling": ceiling}, "frame_coverage": frame_coverage(model_items)}


def model_vs_model(model_items: list[list[dict]], model_names: list[str], iou_threshold: float) -> dict:
    if len(model_items) < 2: raise ValueError("Model vs Model requires at least 2 models")
    pairs = []
    scores = {name: [] for name in model_names}
    for i, j in combinations(range(len(model_items)), 2):
        primary_a = sum((filter_frame(model_items[i], f) for f in ("release", "pitching", "impact")), [])
        primary_b = sum((filter_frame(model_items[j], f) for f in ("release", "pitching", "impact")), [])
        m = detection_metrics(primary_a, primary_b, iou_threshold, overlap_only=True)
        pair = {"model_a": model_names[i], "model_b": model_names[j], **m, "primary_frame_metrics": frame_metrics_pairwise(model_items[i], model_items[j], iou_threshold, True), "all_frame_metrics": detection_metrics(model_items[i], model_items[j], iou_threshold, True)}
        pairs.append(pair)
        for name in (model_names[i], model_names[j]): scores[name].append(m["f1"])
    leaderboard = sorted(({"model": n, "mean_pairwise_f1": (sum(v)/len(v) if v else 0.0), "pairwise_comparisons": len(v)} for n,v in scores.items()), key=lambda x: x["mean_pairwise_f1"], reverse=True)
    return {"methodology": {"comparison_type": "pairwise model agreement", "warning": "Without ground truth, M2M ranks agreement/consistency, not accuracy.", "iou_threshold": iou_threshold, "primary_frames": ["release", "pitching", "impact"]}, "leaderboard": leaderboard, "pairwise": pairs}

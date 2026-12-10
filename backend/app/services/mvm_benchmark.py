from __future__ import annotations

from pathlib import Path
from typing import Callable
import json, math, os, statistics, subprocess, sys, re, shutil

EVENTS = ("release", "pitching", "impact")
ProgressCallback = Callable[[dict], None]


def sid(v):
    """Return the canonical benchmark source ID.

    clip_001.json -> clip_001
    clip_002.json -> clip_002

    The evaluator must preserve the source filename ID instead of
    reducing it to a numeric ID such as 01.
    """
    return Path(v).stem

def event(o, e):
    aliases = {
        "release": ["release_frame", "release", "R"],
        "pitching": ["pitching_frame", "pitch_frame", "pitching", "pitch", "P"],
        "impact": ["impact_frame", "impact", "I"],
    }[e]
    cs = [o] + [o[k] for k in ("pitch_impact_predictions", "gt", "ground_truth", "events") if isinstance(o.get(k), dict)]
    for c in cs:
        for k in aliases:
            if k in c and c[k] is not None:
                try:
                    return int(round(float(c[k])))
                except (TypeError, ValueError):
                    pass
    return None


def points(o):
    """Normalize model predictions and human GT into one internal schema.

    Model predictions use pixel coordinates:
        ball_detections -> frame/cx/cy

    Human GT may use:
        annotations -> Frame/Ball/x/y

    Human GT x/y are normalized coordinates and are converted to pixels
    in memory using the GT resolution. The original GT JSON is never
    modified.
    """
    out = []

    # -----------------------------
    # Model prediction schema
    # -----------------------------
    vals = o.get("ball_detections", o.get("detections", []))

    if isinstance(vals, list):
        for d in vals:
            if not isinstance(d, dict):
                continue

            try:
                frame = d.get("frame")
                if frame is None:
                    continue

                frame = int(round(float(frame)))

                box = d.get("bbox", d.get("box"))
                cx = d.get("cx")
                cy = d.get("cy")

                if box and isinstance(box, list) and len(box) == 4:
                    x, y, w, h = map(float, box)
                    cx = x + w / 2
                    cy = y + h / 2

                if cx is not None and cy is not None:
                    out.append({
                        "frame": frame,
                        "cx": float(cx),
                        "cy": float(cy),
                        "bbox": box if box else None,
                    })

            except (TypeError, ValueError, OverflowError):
                continue

        if out:
            return out

    # -----------------------------
    # Human Ground Truth schema
    # -----------------------------
    annotations = o.get("annotations", [])
    resolution = o.get("resolution")

    if not isinstance(annotations, list):
        return out

    width = height = None

    if isinstance(resolution, (list, tuple)) and len(resolution) >= 2:
        try:
            width = float(resolution[0])
            height = float(resolution[1])
        except (TypeError, ValueError, OverflowError):
            width = height = None

    if width is None or height is None:
        return out

    for d in annotations:
        if not isinstance(d, dict):
            continue

        # Only annotations explicitly marked as the ball.
        ball_flag = d.get("Ball", d.get("ball"))

        if ball_flag not in (1, True, "1", "true", "True"):
            continue

        try:
            frame = d.get("Frame", d.get("frame"))
            x = d.get("x")
            y = d.get("y")

            if frame is None or x is None or y is None:
                continue

            frame = int(round(float(frame)))
            x = float(x)
            y = float(y)

            # Normalized GT -> pixel coordinates.
            cx = x * width
            cy = y * height

            if cx < 0 or cy < 0:
                continue

            out.append({
                "frame": frame,
                "cx": cx,
                "cy": cy,
                "bbox": None,
            })

        except (TypeError, ValueError, OverflowError):
            continue

    return out

def load_json_bytes(raw: bytes, label: str = "JSON"):
    """Parse UTF-8/BOM/UTF-16/Windows-1252 JSON without dropping bytes."""
    last = None
    encodings = ("utf-8-sig", "utf-16", "cp1252", "latin-1")
    for encoding in encodings:
        try:
            value = json.loads(raw.decode(encoding))
            return value if isinstance(value, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            last = exc
    raise ValueError(f"Invalid JSON in {label}: {last}")


def load_json_robust(path: str | Path):
    """Read JSON safely across common encodings used by benchmark exports."""
    p = Path(path)
    return load_json_bytes(p.read_bytes(), p.name)


def load(p):
    return load_json_robust(p)


def match(pred, ref, tol):
    """One-to-one nearest matching, restricted to identical frames.

    The previous implementation compared every prediction with every GT point.
    Indexing by frame preserves the exact matching rule while avoiding the huge
    cross-frame Cartesian product that made evaluation appear to hang.
    """
    pred_by_frame = {}
    ref_by_frame = {}
    for i, p in enumerate(pred):
        pred_by_frame.setdefault(p["frame"], []).append((i, p))
    for j, r in enumerate(ref):
        ref_by_frame.setdefault(r["frame"], []).append((j, r))

    matches = []
    for frame in pred_by_frame.keys() & ref_by_frame.keys():
        candidates = []
        for i, p in pred_by_frame[frame]:
            for j, r in ref_by_frame[frame]:
                d = math.hypot(p["cx"] - r["cx"], p["cy"] - r["cy"])
                if d <= tol:
                    candidates.append((d, i, j))
        candidates.sort(key=lambda x: x[0])
        used_pred, used_ref = set(), set()
        for d, i, j in candidates:
            if i not in used_pred and j not in used_ref:
                used_pred.add(i)
                used_ref.add(j)
                matches.append((d, i, j))
    return matches


def iou(a, b):
    if not a or not b:
        return None
    ax, ay, aw, ah = map(float, a)
    bx, by, bw, bh = map(float, b)
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0


def ball(pred, ref, tol):
    m = match(pred, ref, tol)
    tp = len(m)
    fp = len(pred) - tp
    fn = len(ref) - tp
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    f = 2 * p * r / (p + r) if p + r else 0
    ds = [x[0] for x in m]
    return {
        "precision": p, "recall": r, "f1": f,
        "mean_center_error_px": statistics.mean(ds) if ds else None,
        "tp": tp, "fp": fp, "fn": fn,
    }


def events(pred, gt, e):
    rows, diff = [], []
    ex = a1 = a2 = a5 = miss = total = 0
    for s, g in gt.items():
        gv = event(g, e)
        pv = event(pred.get(s, {}), e)
        if gv is None:
            continue
        total += 1
        if pv is None:
            miss += 1
            rows.append({"source_id": s, "event": e, "ground_truth": gv, "model_frame": None, "delta_frames": None, "status": "model_missed"})
        else:
            d = abs(pv - gv)
            diff.append(d)
            ex += d == 0
            a1 += d <= 1
            a2 += d <= 2
            a5 += d <= 5
            rows.append({"source_id": s, "event": e, "ground_truth": gv, "model_frame": pv, "delta_frames": d, "status": "exact" if d == 0 else "difference"})
    return {
        "ground_truth_events": total, "missing_events": miss,
        "exact_frame_agreement": ex / total if total else None,
        "within_1_frame": a1 / total if total else None,
        "within_2_frames": a2 / total if total else None,
        "within_5_frames": a5 / total if total else None,
        "mean_frame_difference": statistics.mean(diff) if diff else None,
        "median_frame_difference": statistics.median(diff) if diff else None,
        "disagreements": rows,
    }


def evaluate(name, pdir, manifest, tol, progress: ProgressCallback | None = None):
    pred, gt = {}, {}
    pdir = Path(pdir)

    for p in pdir.glob("*.json"):
        if p.name == "progress.json":
            continue
        try:
            pred[sid(p.stem)] = load(p)
        except Exception as exc:
            raise ValueError(f"Cannot read prediction {p.name}: {exc}") from exc

    for r in manifest:
        try:
            o = load_json_robust(Path(r["package_root"]) / r["ground_truth"])
        except Exception as exc:
            raise ValueError(f"Cannot read Ground Truth for {r['source_id']}: {exc}") from exc
        if isinstance(o.get("gt"), dict):
            o = {**o, **o["gt"]}
        gt[r["source_id"]] = o

    # Re-key predictions by source_id for compatibility with older dataset manifests
    pred_by_sid = {}
    for r in manifest:
        pred_key = Path(r["video_name"]).stem
        if pred_key in pred:
            pred_by_sid[r["source_id"]] = pred[pred_key]
    pred = pred_by_sid

    br = []
    total = len(manifest)
    for idx, r in enumerate(manifest, 1):
        s = r["source_id"]
        br.append(ball(points(pred.get(s, {})), points(gt.get(s, {})), tol))
        if progress:
            progress({"phase": "evaluating", "evaluation_clip": idx, "evaluation_total": total, "latest": f"Evaluating {s} ({idx}/{total})"})
        sys.stdout.write(f"\r[Evaluate {name}] {idx}/{total} [{int(idx/total*30)*'='}{(30-int(idx/total*30))*' '}]")
        sys.stdout.flush()
    sys.stdout.write("\n")

    avg = lambda k: statistics.mean([x[k] for x in br if x.get(k) is not None]) if any(x.get(k) is not None for x in br) else None
    ev = {e: events(pred, gt, e) for e in EVENTS}
    parts = [avg(k) for k in ("precision", "recall", "f1")]
    parts.extend(ev[e]["within_2_frames"] for e in EVENTS if ev[e]["within_2_frames"] is not None)
    available = [x for x in parts if x is not None]
    score = statistics.mean(available) if available else 0
    ds = [d for e in EVENTS for d in ev[e]["disagreements"]]
    return {
        "model": name,
        "ball_detection": {
            "precision": avg("precision"), "recall": avg("recall"), "f1": avg("f1"),
            "mean_center_error_px": avg("mean_center_error_px"),
        },
        "events": ev,
        "overall_score": score,
        "ranking_components": {
            "available_metrics": len(available),
            "method": "Mean of available Precision, Recall, F1 and Release/Pitching/Impact within-2-frame agreement.",
        },
        "disagreements": ds,
    }


def runner(model, video_dir, out, device):
    """Run inference and stream runner progress. Existing complete JSONs are skipped by run_benchmark."""
    cmd = [sys.executable, "-m", "runner.benchmark_runner", "--model", str(model), "--video-dir", str(video_dir), "--output-dir", str(out), "--device", device]
    log_path = Path(out) / "runner.log"
    progress_path = Path(out) / "progress.json"
    total = len([p for p in Path(video_dir).iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv"}])
    progress = {"status": "starting", "phase": "inference", "model": Path(model).name, "processed": 0, "total": total, "generated_json": 0, "latest": "Starting model runner…"}
    progress_path.write_text(json.dumps(progress, indent=2), encoding="utf-8")
    with log_path.open("w", encoding="utf-8", buffering=1) as log:
        log.write(f"Starting model: {Path(model).name}\n")
        runner_env = {**os.environ, "PYTORCH_MPS_HIGH_WATERMARK_RATIO": "0.75", "PYTHONUNBUFFERED": "1"}
        pr = subprocess.Popen(cmd, cwd=str(Path(__file__).resolve().parents[2]), env=runner_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        assert pr.stdout is not None
        for raw in pr.stdout:
            line = raw.rstrip("\n")
            log.write(line + "\n")
            m = re.search(r"\[(\d+)\/(\d+)\]\s+(.+?)\s+->\s+(.+?\.json)(?:\s+\(existing\))?\s*$", line)
            if m:
                cur, tot = int(m.group(1)), int(m.group(2))
                progress.update({"status": "running", "phase": "inference", "processed": cur, "total": tot, "generated_json": len([x for x in Path(out).glob("*.json") if x.name != "progress.json"]), "latest": line, "last_video": m.group(3), "last_json": m.group(4)})
                progress_path.write_text(json.dumps(progress, indent=2), encoding="utf-8")
                sys.stdout.write(f"\r[Inference {Path(model).name}] {cur}/{tot} [{int(cur/tot*30)*'='}{(30-int(cur/tot*30))*' '}]")
                sys.stdout.flush()
        sys.stdout.write("\n")
        rc = pr.wait()
    progress["status"] = "completed" if rc == 0 else "failed"
    progress["phase"] = "inference"
    progress["generated_json"] = len([x for x in Path(out).glob("*.json") if x.name != "progress.json"])
    progress["latest"] = "Inference complete — ready for evaluation." if rc == 0 else "Model runner failed."
    progress_path.write_text(json.dumps(progress, indent=2), encoding="utf-8")
    if rc:
        raise RuntimeError(f"Benchmark runner failed for {Path(model).name}: see {log_path}")


def _validate_video(path: Path) -> None:
    import cv2
    if not path.is_file():
        raise FileNotFoundError(f"Benchmark video not found: {path}")
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise ValueError(f"Cannot open benchmark video: {path.name} ({path})")
        ok, _ = cap.read()
        if not ok:
            raise ValueError(f"Cannot decode first frame of benchmark video: {path.name} ({path})")
    finally:
        cap.release()


def _write_state(path: Path, state: dict):
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def run_benchmark(task_id, model_paths, dmeta, out_root, point_tolerance=20, device="cpu"):
    package_root = Path(dmeta["package_root"]).resolve()
    clips_root = Path(dmeta.get("clips_root", package_root / "clips")).resolve()
    manifest = [{**r, "package_root": str(package_root)} for r in dmeta["manifest"]]
    vdir = Path(out_root) / "selected_clips"
    vdir.mkdir(parents=True, exist_ok=True)

    for r in manifest:
        src = (clips_root / r["video"]).resolve()
        dst = vdir / src.name
        _validate_video(src)
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        try:
            dst.symlink_to(src)
        except OSError:
            shutil.copy2(src, dst)
        _validate_video(dst)

    results = []
    run_state = Path(out_root) / "progress.json"
    run_state.parent.mkdir(parents=True, exist_ok=True)
    _write_state(run_state, {"status": "preparing", "phase": "preparing", "total_models": len(model_paths), "completed_models": 0, "current_model": None, "models": []})

    # Expected prediction filenames must match the canonical source IDs.
    # Example:
    #   clip_001.mp4 -> clip_001.json
    #   clip_002.mp4 -> clip_002.json
    # This allows interrupted benchmarks to resume without rerunning
    # models whose prediction JSONs already exist.
    expected = {
        f"{Path(r['video_name']).stem}.json"
        for r in manifest
    }


    for index, item in enumerate(model_paths, 1):
        name, path = item[0], item[1]
        meta = item[2] if len(item) > 2 else {}
        out = Path(out_root) / "predictions" / re.sub(r"[^A-Za-z0-9._-]+", "_", name)
        out.mkdir(parents=True, exist_ok=True)
        existing = {x.name for x in out.glob("*.json") if x.name != "progress.json"}
        initial_status = "completed" if expected.issubset(existing) else "running"
        state_models = [{"name": x[0], "status": "completed" if j < index else (initial_status if j == index else "pending")} for j, x in enumerate(model_paths, 1)]
        _write_state(run_state, {"status": "running", "phase": "inference" if initial_status != "completed" else "evaluating", "total_models": len(model_paths), "completed_models": index - 1, "current_model": name, "current_model_index": index, "models": state_models})

        if expected.issubset(existing):
            print(f"RESUME: {name} already has {len(existing)}/{len(expected)} JSON files. Skipping inference.")
            detail = out / "progress.json"
            _write_state(detail, {"status": "completed", "phase": "inference", "model": Path(path).name, "processed": len(expected), "total": len(expected), "generated_json": len(existing), "latest": "Inference complete — reused existing JSON predictions."})
        else:
            print(f"RUN: {name} has {len(existing)}/{len(expected)} JSON files. Running/resuming inference.")
            runner(path, vdir, out, device)
            existing = {x.name for x in out.glob("*.json") if x.name != "progress.json"}
            if not expected.issubset(existing):
                missing = sorted(expected - existing)
                raise RuntimeError(f"Inference incomplete for {name}; missing JSON files: {', '.join(missing[:10])}")

        def eval_progress(update):
            state = {"status": "running", "phase": update.get("phase", "evaluating"), "total_models": len(model_paths), "completed_models": index - 1, "current_model": name, "current_model_index": index, "models": []}
            for j, x in enumerate(model_paths, 1):
                if j < index:
                    st = "completed"
                elif j == index:
                    st = "evaluating"
                else:
                    st = "pending"
                state["models"].append({"name": x[0], "status": st})
            state.update({k: v for k, v in update.items() if k not in {"models"}})
            _write_state(run_state, state)

        _write_state(run_state, {"status": "running", "phase": "evaluating", "total_models": len(model_paths), "completed_models": index - 1, "current_model": name, "current_model_index": index, "models": [{"name": x[0], "status": "completed" if j < index else "evaluating" if j == index else "pending"} for j, x in enumerate(model_paths, 1)], "evaluation_clip": 0, "evaluation_total": len(manifest), "latest": f"Starting evaluation for {name}…"})
        r = evaluate(name, out, manifest, point_tolerance, progress=eval_progress)
        r.update({"checkpoint_path": str(path), "checkpoint_metadata": meta, "prediction_dir": str(out)})
        results.append(r)
        _write_state(run_state, {"status": "running", "phase": "model_complete", "total_models": len(model_paths), "completed_models": len(results), "current_model": model_paths[index][0] if len(results) < len(model_paths) else None, "current_model_index": index + 1 if len(results) < len(model_paths) else None, "models": [{"name": x[0], "status": "completed" if j <= len(results) else "pending"} for j, x in enumerate(model_paths, 1)], "latest": f"{name} evaluation complete."})

    ranked = sorted(results, key=lambda x: x["overall_score"], reverse=True)
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    best = ranked[0] if ranked else {}
    _write_state(run_state, {"status": "completed", "phase": "ranking_complete", "total_models": len(model_paths), "completed_models": len(results), "current_model": None, "models": [{"name": x["model"], "status": "completed"} for x in ranked], "latest": "Evaluation and ranking complete."})
    return {
        "report_kind": "model_vs_model_benchmark",
        "model_count": len(ranked),
        "benchmark": {
            "evaluated_clips": len(manifest), "total_clips": dmeta.get("total_clips", len(manifest)),
            "ground_truth_source": "Human-annotated Ground Truth JSON",
            "ground_truth_coverage": dmeta.get("ground_truth", {}).get("coverage", 1.0),
            "point_tolerance_px": point_tolerance, "events": list(EVENTS),
            "ranking_method": "Mean of available Precision, Recall, F1 and Release/Pitching/Impact within-2-frame agreement; unavailable metrics are excluded.",
        },
        "models": ranked, "best_model": best,
        "ground_truth": {"status": "validated", "coverage": dmeta.get("ground_truth", {}).get("coverage", 1.0)},
        "deployment": {"selected_model": best.get("model"), "registry_status": "selected", "prediction_api_status": "ready"},
    }

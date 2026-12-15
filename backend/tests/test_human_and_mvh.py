from pathlib import Path
from app.services.human_eval import evaluate_human_vs_ground_truth
from app.services.mvm_benchmark import ball_placement_stats, evaluate
from app.services.reporting import create_csv, create_excel, create_pdf


def test_human_vs_human_ranks_accurate_annotators_and_ball_center():
    gt = {
        "clip_001": {
            "video": "clip_001",
            "resolution": [1920, 1080],
            "release_frame": 12,
            "pitching_frame": 45,
            "impact_frame": 56,
            "annotations": [
                {"Frame": 10, "Ball": 1, "x": 0.5, "y": 0.5},       # px (960, 540)
                {"Frame": 11, "Ball": 1, "x": 0.5, "y": 0.5},       # px (960, 540)
            ],
        }
    }
    # Human 1 & Human 2 match GT exactly (on ball center <= 5 px and exact frames 12, 45, 56)
    h1 = {
        "clip_001": {
            "video": "clip_001",
            "resolution": [1920, 1080],
            "release_frame": 12,
            "pitching_frame": 45,
            "impact_frame": 56,
            "annotations": [
                {"Frame": 10, "Ball": 1, "x": 961 / 1920, "y": 540 / 1080},  # 1 px -> center
                {"Frame": 11, "Ball": 1, "x": 962 / 1920, "y": 540 / 1080},  # 2 px -> center
            ],
        }
    }
    h2 = h1
    # Human 3 puts impact on 59 (+3f mistake), clicks ball edge (10px) and outside ball (25px)
    h3 = {
        "clip_001": {
            "video": "clip_001",
            "resolution": [1920, 1080],
            "release_frame": 12,
            "pitching_frame": 45,
            "impact_frame": 59,
            "annotations": [
                {"Frame": 10, "Ball": 1, "x": 970 / 1920, "y": 540 / 1080},  # 10 px -> edge
                {"Frame": 11, "Ball": 1, "x": 985 / 1920, "y": 540 / 1080},  # 25 px -> outside
            ],
        }
    }

    summary = evaluate_human_vs_ground_truth(gt, {"Human 1": h1, "Human 2": h2, "Human 3": h3})
    assert summary["report_kind"] == "human_vs_human_ground_truth"
    assert summary["annotators"][0]["annotator"] in {"Human 1", "Human 2"}
    assert summary["annotators"][-1]["annotator"] == "Human 3"

    h3_res = summary["annotators"][-1]
    assert h3_res["ball_placement"]["center_count"] == 0
    assert h3_res["ball_placement"]["edge_count"] == 1
    assert h3_res["ball_placement"]["outside_count"] == 1

    impact_row = next(r for r in summary["event_consensus"] if r["event"] == "impact")
    assert impact_row["ground_truth"] == 56
    assert impact_row["majority_frame"] == 56
    assert impact_row["majority_count"] == 2
    assert set(impact_row["accurate_annotators"]) == {"Human 1", "Human 2"}
    assert impact_row["mistake_annotators"][0]["annotator"] == "Human 3"
    assert impact_row["mistake_annotators"][0]["delta_frames"] == 3


def test_ball_placement_and_reports_generation(tmp_path: Path):
    pred = [{"frame": 1, "cx": 102.0, "cy": 100.0}, {"frame": 2, "cx": 110.0, "cy": 100.0}, {"frame": 3, "cx": 118.0, "cy": 100.0}]
    ref = [{"frame": 1, "cx": 100.0, "cy": 100.0}, {"frame": 2, "cx": 100.0, "cy": 100.0}, {"frame": 3, "cx": 100.0, "cy": 100.0}]
    pl = ball_placement_stats(pred, ref, tol=20.0, source_id="clip_001")
    assert pl["center_count"] == 1
    assert pl["edge_count"] == 1
    assert pl["outside_count"] == 1

    gt = {"clip_001": {"video": "clip_001", "resolution": [1920, 1080], "release_frame": 1, "pitching_frame": 2, "impact_frame": 3, "annotations": [{"Frame": 1, "Ball": 1, "x": 0.5, "y": 0.5}]}}
    h1 = gt
    h2 = {"clip_001": {"video": "clip_001", "resolution": [1920, 1080], "release_frame": 1, "pitching_frame": 2, "impact_frame": 5, "annotations": [{"Frame": 1, "Ball": 1, "x": 0.506, "y": 0.5}]}}
    summary = evaluate_human_vs_ground_truth(gt, {"Human 1": h1, "Human 2": h2})

    pdf = tmp_path / "hvh.pdf"
    xlsx = tmp_path / "hvh.xlsx"
    csv = tmp_path / "hvh.csv"
    create_pdf(summary, str(pdf))
    create_excel(summary, str(xlsx))
    create_csv(summary, str(csv))
    assert pdf.stat().st_size > 0
    assert xlsx.stat().st_size > 0
    assert csv.stat().st_size > 0

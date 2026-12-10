# Final Model-vs-Model Benchmark

## Purpose
Run 2..N trained `.pth/.pt` models on the **same frozen benchmark clips**, compare their predictions against the **same human-created Ground Truth**, rank them, select the winner, register it, and expose it through the authenticated Prediction API.

## Inputs
1. Frozen Benchmark ZIP: video clips + one matching Ground Truth JSON per selected clip.
2. 2..N model checkpoints (`.pth`/`.pt`).

The benchmark ZIP may contain 500 clips. The UI defaults to a 50-clip benchmark. The backend freezes a deterministic evenly-spaced subset and validates Ground Truth coverage before the task can run.

## Runner
`backend/runner/benchmark_runner.py` is the adapter based on the supplied `modified_tracknetv5` code. It targets the supplied UnifiedTrackNet checkpoint contract (`pi_head` weights) and emits one JSON per clip containing:
- ball detections
- pitching frame
- impact frame
- inference metadata

Release is reported only when the model JSON contains a release frame. The supplied runner currently does not emit a release prediction, so Release is `N/A` rather than fabricated.

## Evaluation
Each model is evaluated independently against Ground Truth.

### Ball detection
- Precision
- Recall
- F1
- IoU when Ground Truth and predictions contain bounding boxes
- Mean center error in pixels for point detections

The supplied runner emits ball centers (`cx`, `cy`), so IoU is `N/A` unless the Ground Truth also contains bounding boxes.

### Events
For Release, Pitching and Impact when present:
- Exact-frame agreement
- Within ±1 frame
- Within ±2 frames
- Within ±5 frames
- Mean frame difference
- Median frame difference
- Missing events

### Ranking
Overall score is the mean of available normalized:
- ball F1
- mean IoU, when available
- event within-2-frame score

Unavailable metrics are excluded from the score. Checkpoint size and parameter count are informational and do not determine rank.

## Deployment
After completion the highest-ranked model is written to the project Model Registry as the benchmark winner and a `storage/<project>/production/selected_model.json` record is created. The authenticated Prediction API can then run that selected checkpoint on a new video.

## Benchmark package layout
```text
benchmark.zip
├── videos/
│   ├── 01.mp4
│   ├── 02.mp4
│   └── ...
└── ground_truth/
    ├── 01.json
    ├── 02.json
    └── ...
```

Source IDs are normalized so numeric names such as `1`, `001`, and `rohan_001` map to the canonical comparison ID `01`.


### Ground Truth input (final)
The Model-vs-Model task explicitly requires Ground Truth. The UI asks for the benchmark clips ZIP and a separate Ground Truth upload (.json files or one .zip). The backend validates that every selected benchmark clip has a matching Ground Truth source ID before creating the frozen benchmark dataset.

### Runner launch
The server launches the trusted runner from the backend project root so `python -m runner.benchmark_runner` resolves the `runner` package correctly.

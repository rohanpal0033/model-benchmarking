from typing import Dict, Any

SERVICES_CONFIG: Dict[str, Any] = {
    "ball_tracking": {
        "display_name": "🏏 Ball Tracking",
        "description": "Continuous frame-by-frame ball trajectory tracking & delivery events",
        "metrics": [
            "Precision",
            "Recall",
            "F1",
            "Mean Center Error (px)",
            "Release (±2 frames)",
            "Pitching (±2 frames)",
            "Impact (±2 frames)"
        ],
        "default_runner": "runner.benchmark_runner",
        "tolerance_px": 20.0,
        "event_tolerance_frames": 2
    },
    "stump_detection": {
        "display_name": "🪵 Stump Detection",
        "description": "Clean reference keyframe detection for striker and non-striker stumps",
        "metrics": [
            "Detection Success Rate (%)",
            "Stump Bounding Box IoU (>=0.7)",
            "Tip & Base Spatial Offset (px)",
            "False Alarm Rate (%)"
        ],
        "default_runner": "runner.stump_runner",
        "iou_threshold": 0.7
    },
    "pitch_detection": {
        "display_name": "🟩 Pitch Detection",
        "description": "Clean reference keyframe 4-corner pitch homography & crease line alignment",
        "metrics": [
            "4-Corner Homography Distance Error (px)",
            "Popping Crease Alignment Error (px)",
            "Bowling Crease Alignment Error (px)",
            "Corner Coverage (4/4)"
        ],
        "default_runner": "runner.pitch_runner",
        "corner_tolerance_px": 15.0
    }
}

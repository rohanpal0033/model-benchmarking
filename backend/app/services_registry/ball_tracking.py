from pathlib import Path
from typing import Dict, Any, List
from app.services_registry.base import BaseBenchmarkService
from app.services.mvm_benchmark import runner as tracknet_runner, evaluate as tracknet_evaluate

class BallTrackingService(BaseBenchmarkService):
    service_name = "ball_tracking"
    display_name = "🏏 Ball Tracking"
    description = "Continuous frame-by-frame ball trajectory tracking & delivery events"
    metrics_list = [
        "Precision",
        "Recall",
        "F1",
        "Mean Center Error (px)",
        "Release (±2 frames)",
        "Pitching (±2 frames)",
        "Impact (±2 frames)"
    ]

    def run_inference(self, model_checkpoint: Path, clips_dir: Path, output_dir: Path, device: str = "cpu") -> None:
        tracknet_runner(model_checkpoint, clips_dir, output_dir, device)

    def evaluate(self, predictions_dir: Path, manifest: List[Dict[str, Any]], tolerance: float = 20.0, **kwargs) -> Dict[str, Any]:
        model_name = kwargs.get("model_name", "candidate_model")
        progress_cb = kwargs.get("progress")
        return tracknet_evaluate(model_name, predictions_dir, manifest, tolerance, progress=progress_cb)

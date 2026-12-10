from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, List

class BaseBenchmarkService(ABC):
    """
    Standard Plugin Adapter Contract.
    Any new cricket computer vision task (e.g. Ball Tracking, Stump Detection, Pitch Detection)
    implements this interface.
    """
    service_name: str
    display_name: str
    description: str
    metrics_list: List[str]

    @abstractmethod
    def run_inference(self, model_checkpoint: Path, clips_dir: Path, output_dir: Path, device: str = "cpu") -> None:
        """
        Runs candidate model inference on the benchmark clips and saves standardized JSON predictions.
        """
        pass

    @abstractmethod
    def evaluate(self, predictions_dir: Path, manifest: List[Dict[str, Any]], tolerance: float = 20.0, **kwargs) -> Dict[str, Any]:
        """
        Compares candidate predictions with Ground Truth and returns scoring dictionary.
        """
        pass

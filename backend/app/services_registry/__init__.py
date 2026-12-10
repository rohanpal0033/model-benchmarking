from typing import Dict, Optional
from app.services_registry.base import BaseBenchmarkService
from app.services_registry.ball_tracking import BallTrackingService
from app.services_registry.stump_detection import StumpDetectionService
from app.services_registry.pitch_detection import PitchDetectionService

REGISTRY: Dict[str, BaseBenchmarkService] = {
    "ball_tracking": BallTrackingService(),
    "stump_detection": StumpDetectionService(),
    "pitch_detection": PitchDetectionService(),
}

def get_service_adapter(service_name: str) -> Optional[BaseBenchmarkService]:
    return REGISTRY.get(service_name, REGISTRY["ball_tracking"])

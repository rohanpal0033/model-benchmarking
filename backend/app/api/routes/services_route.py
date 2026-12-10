from fastapi import APIRouter
from app.services_registry import REGISTRY

router = APIRouter(prefix="/services", tags=["Services Registry"])

@router.get("")
def list_available_services():
    """Returns all registered computer vision services, descriptions, and metrics."""
    return [
        {
            "service_name": s.service_name,
            "display_name": s.display_name,
            "description": s.description,
            "metrics": s.metrics_list,
        }
        for s in REGISTRY.values()
    ]

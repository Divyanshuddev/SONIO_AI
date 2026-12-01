from fastapi import APIRouter

from app.services.capabilities import get_system_capabilities

router = APIRouter(tags=["System"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "soniq-ai-backend"}


@router.get("/api/system/capabilities")
def capabilities():
    return get_system_capabilities()

import importlib.util
from typing import Any

from app.audio.decoder import SUPPORTED_EXTENSIONS
from app.core.config import settings


def get_system_capabilities() -> dict[str, Any]:
    demucs_ok = importlib.util.find_spec("demucs") is not None
    whisper_ok = importlib.util.find_spec("faster_whisper") is not None and settings.WHISPER_ENABLED
    essentia_ok = importlib.util.find_spec("essentia") is not None

    return {
        "open_source": True,
        "auth_required": False,
        "database_mode": "neon-postgres" if settings.postgres_enabled else "sqlite",
        "storage_mode": "local",
        "demucs_available": demucs_ok,
        "demucs_models": ["htdemucs", "htdemucs_6s"] if demucs_ok else [],
        "whisper_available": whisper_ok,
        "essentia_available": essentia_ok,
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "supported_formats": sorted(ext.lstrip(".").upper() for ext in SUPPORTED_EXTENSIONS),
    }

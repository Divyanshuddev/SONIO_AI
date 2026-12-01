import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.audio.decoder import (
    SUPPORTED_EXTENSIONS,
    compute_waveform_peaks,
    is_supported_filename,
    load_audio_mono,
    probe_audio_metadata,
)
from app.core.config import settings
from app.models.database import get_audio_record, save_audio_record
from app.schemas.audio import AudioUploadResponse

router = APIRouter(prefix="/api/audio", tags=["Audio"])


@router.post("/upload", response_model=AudioUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_audio(file: UploadFile = File(...)):
    original_name = Path(file.filename or "audio.wav").name
    if not is_supported_filename(original_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported audio format '{Path(original_name).suffix}'. "
                f"Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
            ),
        )

    audio_id = uuid.uuid4().hex
    ext = Path(original_name).suffix.lower()
    stored_filename = f"{audio_id}{ext}"
    dest_path = settings.uploads_path / stored_filename

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    total_written = 0

    try:
        with dest_path.open("wb") as out_fp:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_bytes:
                    out_fp.close()
                    dest_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
                    )
                out_fp.write(chunk)

        if total_written == 0:
            dest_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded audio file is empty.",
            )

        duration, sample_rate, channels = probe_audio_metadata(dest_path)
        y_preview, _ = load_audio_mono(dest_path, target_sr=16000)
        peaks = compute_waveform_peaks(y_preview, num_bins=180)
    except HTTPException:
        raise
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to decode uploaded audio file: {exc}",
        ) from exc

    expires_at = (
        datetime.now(UTC) + timedelta(hours=settings.RETENTION_HOURS)
    ).isoformat()

    record = save_audio_record(
        audio_id=audio_id,
        user_id=None,
        filename=stored_filename,
        original_name=original_name,
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=total_written,
        duration_seconds=round(duration, 2),
        sample_rate=sample_rate,
        channels=channels,
        storage_path=str(dest_path),
        waveform_peaks=peaks,
        expires_at=expires_at,
    )

    return AudioUploadResponse(
        audio_id=record["id"],
        filename=record["filename"],
        original_name=record["original_name"],
        content_type=record["content_type"],
        file_size_bytes=record["file_size_bytes"],
        duration_seconds=record["duration_seconds"],
        sample_rate=record["sample_rate"],
        channels=record["channels"],
        waveform_peaks=record["waveform_peaks"],
        stream_url=f"/api/audio/{record['id']}/stream",
        expires_at=record["expires_at"],
    )


@router.get("/{audio_id}/stream")
def stream_audio(audio_id: str):
    record = get_audio_record(audio_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file not found.")
    file_path = Path(record["storage_path"])
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file expired or deleted.")
    return FileResponse(
        path=file_path,
        media_type=record["content_type"] or "audio/mpeg",
        filename=record["original_name"],
    )

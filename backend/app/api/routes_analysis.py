import csv
import io
import json
import shutil
import uuid
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import FileResponse

from app.audio.pipeline import build_initial_stage_details
from app.core.config import settings
from app.models.database import (
    create_analysis_record,
    delete_analysis_record,
    get_analysis_record,
    get_audio_record,
    get_stem_record,
    get_stems_for_analysis,
    list_recent_analyses,
    update_stem_state,
)
from app.schemas.analysis import (
    AnalysisJobResponse,
    AnalysisStartRequest,
    AnalysisStatusResponse,
    StemSeparationRequest,
)
from app.services.capabilities import get_system_capabilities
from app.services.report_pdf import generate_analysis_pdf
from app.workers.job_manager import job_manager

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])
history_router = APIRouter(tags=["History"])


def _serialize_job(record: dict) -> AnalysisJobResponse:
    return AnalysisJobResponse(
        analysis_id=record["id"],
        audio_id=record["audio_id"],
        filename=record["original_name"],
        duration_seconds=record["duration_seconds"],
        file_size_bytes=record["file_size_bytes"],
        stream_url=f"/api/audio/{record['audio_id']}/stream",
        status=record["status"],
        current_stage=record["current_stage"],
        progress=record["progress"],
        stage_details=record["stage_details"],
        error_message=record.get("error_message"),
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        completed_at=record.get("completed_at"),
        report=record.get("report"),
        stem_state=record.get("stem_state"),
    )


def _require_completed_analysis(analysis_id: str) -> dict:
    record = get_analysis_record(analysis_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    if record["status"] != "completed" or not record.get("report"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Analysis is currently '{record['status']}' ({record['progress']}%). Wait for completion.",
        )
    return record


def _build_csv_report(report: dict) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Category", "Name/Label", "Start (s)", "End (s)", "Confidence", "Details"])
    for inst in report.get("instruments", []):
        iv_desc = "; ".join(f"{iv['start']}-{iv['end']}s" for iv in inst.get("intervals", []))
        writer.writerow(
            [
                "Instrument",
                inst.get("name"),
                "",
                "",
                inst.get("confidence"),
                f"Role={inst.get('role')}; Band={inst.get('frequency_band_hz')}; Intervals={iv_desc}",
            ]
        )
    for ch in report.get("music_theory", {}).get("chord_progression", []):
        writer.writerow(
            [
                "Chord",
                ch.get("chord"),
                ch.get("start"),
                ch.get("end"),
                ch.get("confidence"),
                f"Roman={ch.get('roman_numeral')}; Quality={ch.get('quality')}",
            ]
        )
    for sec in report.get("structure", {}).get("sections", []):
        writer.writerow(
            [
                "Structure",
                sec.get("label"),
                sec.get("start"),
                sec.get("end"),
                "",
                f"Energy={sec.get('energy')}; Role={sec.get('dominant_role')}",
            ]
        )
    return buf.getvalue()


@history_router.get("/api/history")
@router.get("/history")
def get_history(ids: str | None = Query(default=None, description="Comma-separated analysis IDs")):
    filter_ids: list[str] | None = None
    if ids is not None:
        filter_ids = [item.strip() for item in ids.split(",") if item.strip()]
    return {"items": list_recent_analyses(limit=50, analysis_ids=filter_ids)}


@router.post("/start", response_model=AnalysisJobResponse, status_code=status.HTTP_202_ACCEPTED)
def start_analysis(payload: AnalysisStartRequest):
    audio = get_audio_record(payload.audio_id)
    if not audio:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uploaded audio ID not found.")

    analysis_id = uuid.uuid4().hex
    record = create_analysis_record(
        analysis_id=analysis_id,
        audio_id=audio["id"],
        user_id=None,
        stage_details=build_initial_stage_details(),
    )
    job_manager.enqueue_analysis(analysis_id)
    return _serialize_job(record)


@router.get("/{analysis_id}", response_model=AnalysisJobResponse)
def get_analysis(analysis_id: str):
    record = get_analysis_record(analysis_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    return _serialize_job(record)


@router.get("/{analysis_id}/status", response_model=AnalysisStatusResponse)
def get_analysis_status(analysis_id: str):
    record = get_analysis_record(analysis_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    return AnalysisStatusResponse(
        analysis_id=record["id"],
        status=record["status"],
        current_stage=record["current_stage"],
        progress=record["progress"],
        stage_details=record["stage_details"],
        error_message=record.get("error_message"),
        updated_at=record["updated_at"],
        completed_at=record.get("completed_at"),
    )


@router.get("/{analysis_id}/instruments")
def get_instruments(analysis_id: str):
    record = _require_completed_analysis(analysis_id)
    report = record["report"]
    return {
        "analysis_id": analysis_id,
        "note": report.get("instrument_detection_note"),
        "instruments": report.get("instruments", []),
    }


@router.get("/{analysis_id}/chords")
def get_chords(analysis_id: str):
    record = _require_completed_analysis(analysis_id)
    theory = record["report"].get("music_theory", {})
    return {
        "analysis_id": analysis_id,
        "key_signature": theory.get("key_signature"),
        "scale_identification": theory.get("scale_identification"),
        "disclaimer": theory.get("transcription_disclaimer"),
        "chord_progression": theory.get("chord_progression", []),
    }


@router.get("/{analysis_id}/structure")
def get_structure(analysis_id: str):
    record = _require_completed_analysis(analysis_id)
    return {
        "analysis_id": analysis_id,
        **record["report"].get("structure", {}),
    }


@router.get("/{analysis_id}/stems")
def get_stems(analysis_id: str):
    record = get_analysis_record(analysis_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")
    caps = get_system_capabilities()
    stem_state = record.get("stem_state") or {
        "status": "idle" if caps["demucs_available"] else "unavailable",
        "model_name": settings.DEMUCS_MODEL,
        "progress": 0,
        "message": (
            "Ready to separate stems with Demucs."
            if caps["demucs_available"]
            else "Demucs is not installed on this server."
        ),
        "stems": [],
    }
    return stem_state


@router.post("/{analysis_id}/separate", status_code=status.HTTP_202_ACCEPTED)
def separate_stems(
    analysis_id: str,
    payload: StemSeparationRequest = StemSeparationRequest(),
):
    record = get_analysis_record(analysis_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    caps = get_system_capabilities()
    if not caps["demucs_available"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Demucs neural stem separation is not available in this environment.",
        )

    current_stem_state = record.get("stem_state") or {}
    if current_stem_state.get("status") in ("queued", "processing"):
        return current_stem_state

    queued_state = {
        "status": "queued",
        "model_name": payload.model_name,
        "progress": 4,
        "message": f"Queued Demucs ({payload.model_name}) separation job...",
        "stems": [],
    }
    update_stem_state(analysis_id, queued_state)
    job_manager.enqueue_stem_separation(analysis_id, payload.model_name)
    return queued_state


@router.get("/{analysis_id}/stems/{stem_id}/stream")
def stream_stem(analysis_id: str, stem_id: str):
    stem = get_stem_record(stem_id)
    if not stem or stem["analysis_id"] != analysis_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stem not found.")
    path = Path(stem["file_path"])
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stem file missing on disk.")
    return FileResponse(path=path, media_type="audio/wav", filename=f"{stem['stem_name']}.wav")


@router.get("/{analysis_id}/stems/{stem_id}/download")
def download_stem(analysis_id: str, stem_id: str):
    stem = get_stem_record(stem_id)
    if not stem or stem["analysis_id"] != analysis_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stem not found.")
    path = Path(stem["file_path"])
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stem file missing on disk.")
    return FileResponse(
        path=path,
        media_type="audio/wav",
        filename=f"{analysis_id}-{stem['stem_name']}.wav",
        headers={"Content-Disposition": f'attachment; filename="{stem["stem_name"]}.wav"'},
    )


@router.get("/{analysis_id}/report")
def export_report(
    analysis_id: str,
    format: str = Query(default="json", pattern="^(json|pdf|csv)$"),
):
    record = _require_completed_analysis(analysis_id)
    report = record["report"]
    stems = (record.get("stem_state") or {}).get("stems", [])

    if format == "json":
        payload = json.dumps({**report, "stems": stems}, indent=2)
        return Response(
            content=payload,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="soniq-analysis-{analysis_id}.json"'
            },
        )

    if format == "csv":
        return Response(
            content=_build_csv_report(report),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="soniq-analysis-{analysis_id}.csv"'
            },
        )

    pdf_bytes = generate_analysis_pdf(report, stems=stems)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="soniq-analysis-{analysis_id}.pdf"'
        },
    )


@router.get("/{analysis_id}/bundle")
def download_bundle(analysis_id: str):
    """Download complete analysis package (PDF, JSON, CSV + any separated WAV stems) as ZIP."""
    record = _require_completed_analysis(analysis_id)
    report = record["report"]
    stem_meta = (record.get("stem_state") or {}).get("stems", [])
    stem_records = get_stems_for_analysis(analysis_id)

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            f"soniq-analysis-{analysis_id}.json",
            json.dumps({**report, "stems": stem_meta}, indent=2),
        )
        zf.writestr(
            f"soniq-analysis-{analysis_id}.csv",
            _build_csv_report(report),
        )
        zf.writestr(
            f"soniq-analysis-{analysis_id}.pdf",
            generate_analysis_pdf(report, stems=stem_meta),
        )
        for stem in stem_records:
            stem_path = Path(stem["file_path"])
            if stem_path.exists():
                zf.write(stem_path, arcname=f"stems/{stem['stem_name']}.wav")

    return Response(
        content=zip_buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="soniq-bundle-{analysis_id}.zip"'
        },
    )


@router.delete("/{analysis_id}")
def delete_analysis(analysis_id: str):
    existing = get_analysis_record(analysis_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found.")

    res = delete_analysis_record(analysis_id)
    if res:
        for p in res.get("stem_paths", []):
            Path(p).unlink(missing_ok=True)
        stem_dir = settings.stems_path / analysis_id
        if stem_dir.exists():
            shutil.rmtree(stem_dir, ignore_errors=True)
    return {"deleted": True, "analysis_id": analysis_id}

import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.audio.pipeline import build_initial_stage_details, run_full_analysis_pipeline
from app.audio.stems import run_demucs_separation
from app.core.config import settings
from app.models.database import (
    delete_stems_for_analysis,
    get_analysis_record,
    get_audio_record,
    save_stem_record,
    update_analysis_progress,
    update_stem_state,
)

logger = logging.getLogger(__name__)


class BackgroundJobManager:
    """ThreadPool-backed asynchronous worker pool for audio analysis and stem separation."""

    def __init__(self, max_workers: int = 2) -> None:
        self._max_workers = max_workers
        self._executor: ThreadPoolExecutor | None = None

    def _get_executor(self) -> ThreadPoolExecutor:
        if self._executor is None or getattr(self._executor, "_shutdown", False):
            self._executor = ThreadPoolExecutor(
                max_workers=self._max_workers,
                thread_name_prefix="soniq-worker",
            )
        return self._executor

    def enqueue_analysis(self, analysis_id: str) -> None:
        self._get_executor().submit(self._run_analysis_task, analysis_id)

    def enqueue_stem_separation(self, analysis_id: str, model_name: str) -> None:
        self._get_executor().submit(self._run_stems_task, analysis_id, model_name)

    def _run_analysis_task(self, analysis_id: str) -> None:
        record = get_analysis_record(analysis_id)
        if not record:
            return
        audio = get_audio_record(record["audio_id"])
        if not audio:
            update_analysis_progress(
                analysis_id,
                status="failed",
                current_stage="decoding",
                progress=0,
                stage_details=build_initial_stage_details(),
                error_message="Audio file metadata not found.",
            )
            return

        file_path = Path(audio["storage_path"])
        if not file_path.exists():
            update_analysis_progress(
                analysis_id,
                status="failed",
                current_stage="decoding",
                progress=0,
                stage_details=build_initial_stage_details(),
                error_message="Uploaded audio file no longer exists on disk.",
            )
            return

        def on_progress(stage: str, pct: int, stage_details: list[dict[str, Any]]) -> None:
            try:
                update_analysis_progress(
                    analysis_id,
                    status="processing",
                    current_stage=stage,
                    progress=pct,
                    stage_details=stage_details,
                )
            except Exception as cb_exc:
                logger.warning("Failed to persist stage %s progress for %s: %s", stage, analysis_id, cb_exc)

        try:
            report = run_full_analysis_pipeline(
                analysis_id=analysis_id,
                audio_id=audio["id"],
                filename=audio["original_name"],
                file_path=file_path,
                created_at=record["created_at"],
                progress_callback=on_progress,
            )
            final_record = get_analysis_record(analysis_id)
            stages = final_record["stage_details"] if final_record else build_initial_stage_details()
            update_analysis_progress(
                analysis_id,
                status="completed",
                current_stage="completed",
                progress=100,
                stage_details=stages,
                report=report,
                completed=True,
            )
            logger.info("Completed analysis %s successfully.", analysis_id)
        except Exception as exc:
            logger.exception("Analysis job %s failed", analysis_id)
            current = get_analysis_record(analysis_id)
            stages = current["stage_details"] if current else build_initial_stage_details()
            for s in stages:
                if s["status"] == "in_progress":
                    s["status"] = "failed"
                    s["message"] = str(exc)
            update_analysis_progress(
                analysis_id,
                status="failed",
                current_stage=current["current_stage"] if current else "failed",
                progress=current["progress"] if current else 0,
                stage_details=stages,
                error_message=str(exc),
            )

    def _run_stems_task(self, analysis_id: str, model_name: str) -> None:
        record = get_analysis_record(analysis_id)
        if not record:
            return
        file_path = Path(record["storage_path"])
        if not file_path.exists():
            update_stem_state(
                analysis_id,
                {
                    "status": "failed",
                    "model_name": model_name,
                    "progress": 0,
                    "message": "Original audio file not found on disk.",
                    "stems": [],
                },
            )
            return

        def on_stem_progress(pct: int, msg: str) -> None:
            update_stem_state(
                analysis_id,
                {
                    "status": "processing",
                    "model_name": model_name,
                    "progress": pct,
                    "message": msg,
                    "stems": [],
                },
            )

        try:
            # Clean any prior stems for this analysis before generating new model output
            old_paths = delete_stems_for_analysis(analysis_id)
            for p in old_paths:
                Path(p).unlink(missing_ok=True)

            out_dir = settings.stems_path / analysis_id
            stem_items = run_demucs_separation(
                audio_path=file_path,
                output_dir=out_dir,
                model_name=model_name,
                progress_cb=on_stem_progress,
            )

            saved_stems: list[dict[str, Any]] = []
            for item in stem_items:
                stem_id = uuid.uuid4().hex
                row = save_stem_record(
                    stem_id=stem_id,
                    analysis_id=analysis_id,
                    model_name=str(item["model_name"]),
                    stem_name=str(item["stem_name"]),
                    file_path=str(item["file_path"]),
                    file_size_bytes=int(item["file_size_bytes"]),
                    duration_seconds=float(item["duration_seconds"]),
                    waveform_peaks=list(item["waveform_peaks"]),  # type: ignore[arg-type]
                )
                saved_stems.append(
                    {
                        "id": row["id"],
                        "analysis_id": analysis_id,
                        "model_name": row["model_name"],
                        "stem_name": row["stem_name"],
                        "file_size_bytes": row["file_size_bytes"],
                        "duration_seconds": row["duration_seconds"],
                        "waveform_peaks": row["waveform_peaks"],
                        "stream_url": f"/api/analysis/{analysis_id}/stems/{row['id']}/stream",
                        "download_url": f"/api/analysis/{analysis_id}/stems/{row['id']}/download",
                    }
                )

            update_stem_state(
                analysis_id,
                {
                    "status": "completed",
                    "model_name": model_name,
                    "progress": 100,
                    "message": f"Generated {len(saved_stems)} real stems via {model_name}.",
                    "stems": saved_stems,
                },
            )
            logger.info("Stem separation completed for %s (%d stems)", analysis_id, len(saved_stems))
        except Exception as exc:
            logger.exception("Stem separation failed for %s", analysis_id)
            update_stem_state(
                analysis_id,
                {
                    "status": "failed",
                    "model_name": model_name,
                    "progress": 0,
                    "message": f"Stem separation failed: {exc}",
                    "stems": [],
                },
            )

    def shutdown(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=False)
            self._executor = None


job_manager = BackgroundJobManager(max_workers=settings.MAX_WORKERS)

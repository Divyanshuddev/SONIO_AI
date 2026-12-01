import json
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import settings

logger = logging.getLogger(__name__)
_db_lock = Lock()
_pg_pool: ConnectionPool | None = None
_pg_pool_url: str = ""


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _is_postgres() -> bool:
    return settings.postgres_enabled


def _get_pg_pool() -> ConnectionPool:
    global _pg_pool, _pg_pool_url
    target_url = settings.normalized_database_url
    with _db_lock:
        if _pg_pool is not None and _pg_pool_url != target_url:
            _pg_pool.close()
            _pg_pool = None
        if _pg_pool is None:
            _pg_pool = ConnectionPool(
                conninfo=target_url,
                min_size=1,
                max_size=5,
                timeout=15.0,
                max_idle=300.0,
                check=ConnectionPool.check_connection,
                kwargs={"row_factory": dict_row},
            )
            _pg_pool_url = target_url
        return _pg_pool


def close_db() -> None:
    global _pg_pool, _pg_pool_url
    with _db_lock:
        if _pg_pool is not None:
            _pg_pool.close()
            _pg_pool = None
            _pg_pool_url = ""


def _adapt_sql(query: str) -> str:
    return query.replace("?", "%s") if _is_postgres() else query


@contextmanager
def get_conn() -> Iterator[Any]:
    if _is_postgres():
        pool = _get_pg_pool()
        with pool.connection() as conn:
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return

    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    if _is_postgres():
        logger.info("Initializing Neon PostgreSQL schema...")
        with get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audio_files (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    filename TEXT NOT NULL,
                    original_name TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    file_size_bytes BIGINT NOT NULL,
                    duration_seconds DOUBLE PRECISION NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    channels INTEGER NOT NULL,
                    storage_path TEXT NOT NULL,
                    waveform_peaks TEXT NOT NULL DEFAULT '[]',
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    audio_id TEXT NOT NULL REFERENCES audio_files(id) ON DELETE CASCADE,
                    user_id TEXT,
                    status TEXT NOT NULL DEFAULT 'queued',
                    current_stage TEXT NOT NULL DEFAULT 'queued',
                    progress INTEGER NOT NULL DEFAULT 0,
                    stage_details TEXT NOT NULL DEFAULT '[]',
                    report_json TEXT,
                    stem_state_json TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stems (
                    id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                    model_name TEXT NOT NULL,
                    stem_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_size_bytes BIGINT NOT NULL,
                    duration_seconds DOUBLE PRECISION NOT NULL,
                    waveform_peaks TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_audio_expires ON audio_files(expires_at)"
            )
        return

    db_file = settings.db_path
    with _db_lock:
        conn = sqlite3.connect(db_file)
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS audio_files (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    filename TEXT NOT NULL,
                    original_name TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    duration_seconds REAL NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    channels INTEGER NOT NULL,
                    storage_path TEXT NOT NULL,
                    waveform_peaks TEXT NOT NULL DEFAULT '[]',
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    audio_id TEXT NOT NULL,
                    user_id TEXT,
                    status TEXT NOT NULL DEFAULT 'queued',
                    current_stage TEXT NOT NULL DEFAULT 'queued',
                    progress INTEGER NOT NULL DEFAULT 0,
                    stage_details TEXT NOT NULL DEFAULT '[]',
                    report_json TEXT,
                    stem_state_json TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT,
                    FOREIGN KEY (audio_id) REFERENCES audio_files(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS stems (
                    id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    stem_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    duration_seconds REAL NOT NULL,
                    waveform_peaks TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_audio_expires ON audio_files(expires_at);
                """
            )
            conn.commit()
        finally:
            conn.close()


# ---- Audio File Queries ----

def save_audio_record(
    audio_id: str,
    user_id: str | None,
    filename: str,
    original_name: str,
    content_type: str,
    file_size_bytes: int,
    duration_seconds: float,
    sample_rate: int,
    channels: int,
    storage_path: str,
    waveform_peaks: list[float],
    expires_at: str,
) -> dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            _adapt_sql(
                """
                INSERT INTO audio_files (
                    id, user_id, filename, original_name, content_type, file_size_bytes,
                    duration_seconds, sample_rate, channels, storage_path, waveform_peaks,
                    expires_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
            ),
            (
                audio_id,
                user_id,
                filename,
                original_name,
                content_type,
                file_size_bytes,
                duration_seconds,
                sample_rate,
                channels,
                storage_path,
                json.dumps(waveform_peaks),
                expires_at,
                now,
            ),
        )
        row = conn.execute(
            _adapt_sql("SELECT * FROM audio_files WHERE id = ?"), (audio_id,)
        ).fetchone()
        return _decode_audio_row(dict(row))


def get_audio_record(audio_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            _adapt_sql("SELECT * FROM audio_files WHERE id = ?"), (audio_id,)
        ).fetchone()
        return _decode_audio_row(dict(row)) if row else None


def _decode_audio_row(row: dict[str, Any]) -> dict[str, Any]:
    row["waveform_peaks"] = json.loads(row.get("waveform_peaks") or "[]")
    return row


# ---- Analysis Queries ----

def create_analysis_record(
    analysis_id: str,
    audio_id: str,
    user_id: str | None,
    stage_details: list[dict[str, Any]],
) -> dict[str, Any]:
    now = utc_now_iso()
    default_stem_state = {
        "status": "idle",
        "model_name": settings.DEMUCS_MODEL,
        "progress": 0,
        "message": "Stem separation not started yet.",
        "stems": [],
    }
    with get_conn() as conn:
        conn.execute(
            _adapt_sql(
                """
                INSERT INTO analyses (
                    id, audio_id, user_id, status, current_stage, progress,
                    stage_details, stem_state_json, created_at, updated_at
                )
                VALUES (?, ?, ?, 'queued', 'queued', 0, ?, ?, ?, ?)
                """
            ),
            (
                analysis_id,
                audio_id,
                user_id,
                json.dumps(stage_details),
                json.dumps(default_stem_state),
                now,
                now,
            ),
        )
    return get_analysis_record(analysis_id)  # type: ignore[return-value]


def update_analysis_progress(
    analysis_id: str,
    *,
    status: str,
    current_stage: str,
    progress: int,
    stage_details: list[dict[str, Any]],
    report: dict[str, Any] | None = None,
    error_message: str | None = None,
    completed: bool = False,
) -> None:
    now = utc_now_iso()
    completed_at = now if completed else None
    with get_conn() as conn:
        conn.execute(
            _adapt_sql(
                """
                UPDATE analyses
                SET status = ?,
                    current_stage = ?,
                    progress = ?,
                    stage_details = ?,
                    report_json = COALESCE(?, report_json),
                    error_message = ?,
                    updated_at = ?,
                    completed_at = COALESCE(?, completed_at)
                WHERE id = ?
                """
            ),
            (
                status,
                current_stage,
                progress,
                json.dumps(stage_details),
                json.dumps(report) if report is not None else None,
                error_message,
                now,
                completed_at,
                analysis_id,
            ),
        )


def update_stem_state(analysis_id: str, stem_state: dict[str, Any]) -> None:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            _adapt_sql("UPDATE analyses SET stem_state_json = ?, updated_at = ? WHERE id = ?"),
            (json.dumps(stem_state), now, analysis_id),
        )


def save_stem_record(
    stem_id: str,
    analysis_id: str,
    model_name: str,
    stem_name: str,
    file_path: str,
    file_size_bytes: int,
    duration_seconds: float,
    waveform_peaks: list[float],
) -> dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            _adapt_sql(
                """
                INSERT INTO stems (
                    id, analysis_id, model_name, stem_name, file_path,
                    file_size_bytes, duration_seconds, waveform_peaks, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
            ),
            (
                stem_id,
                analysis_id,
                model_name,
                stem_name,
                file_path,
                file_size_bytes,
                duration_seconds,
                json.dumps(waveform_peaks),
                now,
            ),
        )
        row = conn.execute(
            _adapt_sql("SELECT * FROM stems WHERE id = ?"), (stem_id,)
        ).fetchone()
        return _decode_stem_row(dict(row))


def delete_stems_for_analysis(analysis_id: str) -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            _adapt_sql("SELECT file_path FROM stems WHERE analysis_id = ?"), (analysis_id,)
        ).fetchall()
        paths = [dict(r)["file_path"] for r in rows]
        conn.execute(_adapt_sql("DELETE FROM stems WHERE analysis_id = ?"), (analysis_id,))
        return paths


def get_stem_record(stem_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            _adapt_sql("SELECT * FROM stems WHERE id = ?"), (stem_id,)
        ).fetchone()
        return _decode_stem_row(dict(row)) if row else None


def get_stems_for_analysis(analysis_id: str) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            _adapt_sql("SELECT * FROM stems WHERE analysis_id = ? ORDER BY stem_name ASC"),
            (analysis_id,),
        ).fetchall()
        return [_decode_stem_row(dict(r)) for r in rows]


def _decode_stem_row(row: dict[str, Any]) -> dict[str, Any]:
    row["waveform_peaks"] = json.loads(row.get("waveform_peaks") or "[]")
    return row


def get_analysis_record(analysis_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            _adapt_sql(
                """
                SELECT a.id, a.audio_id, a.user_id, a.status, a.current_stage, a.progress,
                       a.stage_details, a.report_json, a.stem_state_json, a.error_message,
                       a.created_at, a.updated_at, a.completed_at,
                       af.original_name, af.filename, af.duration_seconds, af.file_size_bytes,
                       af.storage_path, af.sample_rate, af.channels, af.waveform_peaks
                FROM analyses a
                JOIN audio_files af ON af.id = a.audio_id
                WHERE a.id = ?
                """
            ),
            (analysis_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["stage_details"] = json.loads(d.get("stage_details") or "[]")
        d["report"] = json.loads(d["report_json"]) if d.get("report_json") else None
        d["stem_state"] = (
            json.loads(d["stem_state_json"]) if d.get("stem_state_json") else None
        )
        d["waveform_peaks"] = json.loads(d.get("waveform_peaks") or "[]")
        return d


def list_recent_analyses(
    limit: int = 50,
    analysis_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if analysis_ids is not None:
            if not analysis_ids:
                return []
            placeholders = ",".join("?" for _ in analysis_ids)
            rows = conn.execute(
                _adapt_sql(
                    f"""
                    SELECT a.id, a.audio_id, a.status, a.progress, a.report_json,
                           a.created_at, a.completed_at,
                           af.original_name, af.duration_seconds, af.file_size_bytes
                    FROM analyses a
                    JOIN audio_files af ON af.id = a.audio_id
                    WHERE a.id IN ({placeholders})
                    ORDER BY a.created_at DESC
                    LIMIT ?
                    """
                ),
                (*analysis_ids, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                _adapt_sql(
                    """
                    SELECT a.id, a.audio_id, a.status, a.progress, a.report_json,
                           a.created_at, a.completed_at,
                           af.original_name, af.duration_seconds, af.file_size_bytes
                    FROM analyses a
                    JOIN audio_files af ON af.id = a.audio_id
                    ORDER BY a.created_at DESC
                    LIMIT ?
                    """
                ),
                (limit,),
            ).fetchall()

        results: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            report = json.loads(d["report_json"]) if d.get("report_json") else None
            general = report.get("general", {}) if report else {}
            results.append(
                {
                    "analysis_id": d["id"],
                    "audio_id": d["audio_id"],
                    "filename": d["original_name"],
                    "duration_seconds": d["duration_seconds"],
                    "file_size_bytes": d["file_size_bytes"],
                    "status": d["status"],
                    "progress": d["progress"],
                    "tempo_bpm": general.get("tempo_bpm"),
                    "musical_key": (
                        f"{general.get('musical_key')} {general.get('scale_type')}"
                        if general.get("musical_key")
                        else None
                    ),
                    "estimated_genre": general.get("estimated_genre"),
                    "created_at": d["created_at"],
                    "completed_at": d.get("completed_at"),
                }
            )
        return results


def delete_analysis_record(analysis_id: str) -> dict[str, Any] | None:
    record = get_analysis_record(analysis_id)
    if not record:
        return None
    stem_paths = delete_stems_for_analysis(analysis_id)
    with get_conn() as conn:
        conn.execute(_adapt_sql("DELETE FROM analyses WHERE id = ?"), (analysis_id,))
    return {"record": record, "stem_paths": stem_paths}


def mark_interrupted_jobs_failed() -> int:
    """Mark any orphaned queued/processing jobs from a previous crash/restart as failed."""
    now = utc_now_iso()
    msg = "Analysis worker was interrupted by server restart. Please click Retry or re-upload."
    with get_conn() as conn:
        cur = conn.execute(
            _adapt_sql(
                """
                UPDATE analyses
                SET status = 'failed',
                    error_message = ?,
                    updated_at = ?
                WHERE status IN ('queued', 'processing')
                """
            ),
            (msg, now),
        )
        return getattr(cur, "rowcount", 0) or 0


def cleanup_expired_audio() -> int:
    now = utc_now_iso()
    removed = 0
    with get_conn() as conn:
        rows = conn.execute(
            _adapt_sql("SELECT id, storage_path FROM audio_files WHERE expires_at < ?"),
            (now,),
        ).fetchall()
        for row in rows:
            row_dict = dict(row)
            p = Path(row_dict["storage_path"])
            if p.exists():
                p.unlink(missing_ok=True)
            conn.execute(
                _adapt_sql("DELETE FROM audio_files WHERE id = ?"), (row_dict["id"],)
            )
            removed += 1
    return removed

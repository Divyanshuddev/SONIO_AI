import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_analysis import history_router
from app.api.routes_analysis import router as analysis_router
from app.api.routes_audio import router as audio_router
from app.api.routes_system import router as system_router
from app.core.config import settings
from app.core.logging_config import setup_logging
from app.core.rate_limit import RateLimitMiddleware
from app.models.database import (
    cleanup_expired_audio,
    close_db,
    init_db,
    mark_interrupted_jobs_failed,
)
from app.workers.job_manager import job_manager

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    interrupted = mark_interrupted_jobs_failed()
    if interrupted:
        logger.warning("Marked %d interrupted analysis jobs as failed on startup.", interrupted)
    removed = cleanup_expired_audio()
    if removed:
        logger.info("Cleaned up %d expired audio files on startup.", removed)
    yield
    job_manager.shutdown()
    close_db()


app = FastAPI(
    title="SONIQ AI — Open Source Music Intelligence API",
    description=(
        "Open-source REST API for real audio MIR analysis, chord & key estimation, "
        "song structure segmentation, Whisper vocal transcription, and Demucs stem separation."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware, max_requests_per_minute=settings.RATE_LIMIT_PER_MINUTE)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system_router)
app.include_router(audio_router)
app.include_router(analysis_router)
app.include_router(history_router)

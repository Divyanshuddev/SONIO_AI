import io
import time
import zipfile

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def _make_wav_bytes(duration: float = 3.5, sr: int = 22050) -> bytes:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    sig = 0.3 * np.sin(2 * np.pi * 220.0 * t) + 0.2 * np.sin(2 * np.pi * 440.0 * t)
    buf = io.BytesIO()
    sf.write(buf, sig, sr, format="WAV")
    return buf.getvalue()


def test_health_and_capabilities(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "")
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        caps = client.get("/api/system/capabilities")
        assert caps.status_code == 200
        data = caps.json()
        assert data["open_source"] is True
        assert data["auth_required"] is False
        assert data["database_mode"] in ("sqlite", "neon-postgres")
        assert data["demucs_available"] is True
        assert "WAV" in data["supported_formats"]


def test_neon_postgres_url_normalization(monkeypatch):
    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        "postgres://user:pass@ep-cool-lab-123-pooler.us-east-2.aws.neon.tech/neondb",
    )
    assert settings.postgres_enabled is True
    assert settings.normalized_database_url.startswith("postgresql://")
    assert "sslmode=require" in settings.normalized_database_url


def test_open_upload_analysis_and_export(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "")
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(settings, "WHISPER_ENABLED", False)

    with TestClient(app) as client:
        # 1. Unsupported extension rejected cleanly
        bad_up = client.post(
            "/api/audio/upload",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert bad_up.status_code == 400

        # 2. Upload valid WAV without auth
        wav_bytes = _make_wav_bytes()
        up = client.post(
            "/api/audio/upload",
            files={"file": ("synth_loop.wav", wav_bytes, "audio/wav")},
        )
        assert up.status_code == 201
        audio_id = up.json()["audio_id"]
        assert len(up.json()["waveform_peaks"]) == 180

        # 3. Start async analysis and poll to completion
        start = client.post(
            "/api/analysis/start",
            json={"audio_id": audio_id},
        )
        assert start.status_code == 202
        analysis_id = start.json()["analysis_id"]

        st = {}
        for _ in range(120):
            st = client.get(f"/api/analysis/{analysis_id}/status").json()
            if st["status"] in ("completed", "failed"):
                break
            time.sleep(0.15)

        assert st["status"] == "completed"
        assert st["progress"] == 100

        # 4. Sub-endpoints and exports (PDF, JSON, CSV, ZIP bundle)
        full = client.get(f"/api/analysis/{analysis_id}")
        assert full.status_code == 200
        assert full.json()["report"]["general"]["tempo_bpm"] > 0

        inst = client.get(f"/api/analysis/{analysis_id}/instruments")
        assert inst.status_code == 200

        chords = client.get(f"/api/analysis/{analysis_id}/chords")
        assert chords.status_code == 200

        struct = client.get(f"/api/analysis/{analysis_id}/structure")
        assert struct.status_code == 200

        pdf_res = client.get(f"/api/analysis/{analysis_id}/report?format=pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content[:4] == b"%PDF"

        csv_res = client.get(f"/api/analysis/{analysis_id}/report?format=csv")
        assert csv_res.status_code == 200
        assert "Category,Name/Label" in csv_res.text

        json_res = client.get(f"/api/analysis/{analysis_id}/report?format=json")
        assert json_res.status_code == 200
        assert json_res.json()["analysis_id"] == analysis_id

        bundle_res = client.get(f"/api/analysis/{analysis_id}/bundle")
        assert bundle_res.status_code == 200
        assert bundle_res.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(bundle_res.content)) as zf:
            names = zf.namelist()
            assert f"soniq-analysis-{analysis_id}.pdf" in names
            assert f"soniq-analysis-{analysis_id}.json" in names
            assert f"soniq-analysis-{analysis_id}.csv" in names

        # 5. History & delete without auth
        hist = client.get(f"/api/history?ids={analysis_id}")
        assert hist.status_code == 200
        assert len(hist.json()["items"]) == 1

        del_res = client.delete(f"/api/analysis/{analysis_id}")
        assert del_res.status_code == 200

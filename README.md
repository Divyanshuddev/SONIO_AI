# SONIQ AI — Open Source AI Music Analyzer & Stem Studio

> **Upload any song — zero sign-up required. Let AI uncover its instruments, melodies, chords, rhythm, structure, vocals, stems, and download the complete report.**

SONIQ AI is an open-source, production-quality music analysis platform that combines real signal processing (Librosa, SciPy, Demucs, Faster-Whisper) with a dark-mode Next.js studio interface. Every analysis result is computed from the actual audio — no fake results, no accounts, and no paywalls.

---

## ✨ Features

| Category | What SONIQ AI delivers |
|---|---|
| 🎵 **General Info** | Duration, estimated genre, mood, energy, BPM, key/scale, time signature, loudness, dynamic range |
| 🎸 **Instrument Detection** | Multi-band spectral profiling — piano, guitar, bass, drums, strings, brass, synths & more — with confidence, role, and time intervals |
| 🎼 **Music Theory** | Krumhansl-Schmuckler key detection, chord templates, chord progression timeline, Roman-numeral analysis, melodic/bassline pitch tracking |
| 🥁 **Rhythm & Tempo** | Real BPM via `librosa.beat`, beat/downbeat positions, swing/groove characteristics, rhythmic change detection |
| 🗺️ **Song Structure** | MFCC + chroma novelty-curve segmentation → Intro / Verse / Pre-chorus / Chorus / Bridge / Outro |
| 🎤 **Vocal Analysis** | Vocal activity detection, pitch register, Faster-Whisper ASR transcription, harmonic separation |
| 🎚️ **Production Analysis** | Reverb RT60, stereo width, panning heatmap, 7-band EQ, crest-factor compression, delay autocorrelation |
| 🔀 **Stem Separation** | Real Demucs `htdemucs` / `htdemucs_6s` neural separation → Vocals / Drums / Bass / Guitar / Piano / Other |
| 📊 **8-Tab Dashboard** | Interactive charts, beat timelines, chord timelines, clickable seek, multitrack stem mixer |
| 📦 **Final Result Downloads** | Download **PDF Report**, **JSON Data**, **CSV Timelines**, individual **WAV Stems**, or a single **Complete ZIP Bundle** |
| 🔓 **100% Open Source** | Zero authentication, zero sign-up, browser-local recent track library |

---

## 🛠 Technology Stack

### Frontend (Vercel-ready)
- **Next.js 16** (App Router, Turbopack)
- **React 19 + TypeScript**
- **Tailwind CSS v4** — dark-only design system
- **Framer Motion** — animations & transitions
- **Lucide React** — icons

### Backend (Render-ready)
- **Python 3.11 / FastAPI**
- **UV** — dependency management (`pyproject.toml` + `uv.lock`)
- **Librosa + SciPy + NumPy** — MIR and audio signal processing
- **Demucs 4** (`htdemucs` / `htdemucs_6s`) — neural stem separation
- **Faster-Whisper** — ASR vocal transcription
- **ReportLab** — PDF report generation
- **Neon PostgreSQL (`psycopg` + `psycopg_pool`)** — Serverless Postgres persistence in production (falls back to **SQLite WAL** locally when `DATABASE_URL` is unset)

> **Note — Essentia:** No pre-built `essentia` wheel exists for CPython 3.11 on Linux. All MIR tasks run using Librosa and SciPy.

---

## ⚙️ Local Development Setup

### Prerequisites
- **Node.js** 18+
- **UV** (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **Python** 3.11 (managed by UV)
- **FFmpeg** (`sudo apt install ffmpeg` / `brew install ffmpeg`)

### 1 — Backend

```bash
cd backend
cp ../.env.example .env    # or use existing backend/.env
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API live at **http://127.0.0.1:8000** · Interactive Swagger docs: **http://127.0.0.1:8000/docs**

### 2 — Frontend

```bash
cd frontend
cp .env.example .env.local  # or use existing frontend/.env.local
npm install
npm run dev
```

UI live at **http://localhost:3000**

---

## 🚀 Deploying to Render (Backend) & Vercel (Frontend)

### 1 — Deploy Backend to Render

This repository includes a root [`render.yaml`](render.yaml) Render Blueprint:

1. Push this repository to GitHub.
2. In **Render**, choose **New → Blueprint** (or **New → Web Service** with Root Directory set to `backend`).
3. Render uses `render.yaml` automatically:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install --upgrade pip && pip install uv && uv sync --frozen --no-dev`
   - **Start Command**: `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
4. Set `DATABASE_URL` in Render to your **Neon PostgreSQL pooled connection string** (`-pooler` hostname with `?sslmode=require`, e.g. `postgresql://user:pass@ep-xxx-pooler.region.aws.neon.tech/neondb?sslmode=require`). Tables (`audio_files`, `analyses`, `stems`) are auto-created on startup.
5. Set `FRONTEND_URL` to your deployed Vercel URL (e.g. `https://soniq-ai.vercel.app`). `CORS_ORIGIN_REGEX=https://.*\.vercel\.app` is already configured so Vercel preview and production URLs work out of the box.

> **Render Memory Tip:** PyTorch + Demucs + Whisper models use ~1.5–2.5 GB RAM. `render.yaml` defaults to `plan: standard` (2 GB RAM) and `WHISPER_MODEL_SIZE=tiny` with `MAX_WORKERS=1`. If running on a 512 MB tier, set `WHISPER_ENABLED=false` to avoid OOM errors.

### 2 — Deploy Frontend to Vercel

This repository includes [`frontend/vercel.json`](frontend/vercel.json):

1. In **Vercel**, import the GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add Environment Variable:
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-backend>.onrender.com`
4. Deploy!

---

## 🔌 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/api/system/capabilities` | Installed model capabilities |
| `POST` | `/api/audio/upload` | Upload audio file |
| `GET` | `/api/audio/{id}/stream` | Stream uploaded audio |
| `POST` | `/api/analysis/start` | Start async analysis job |
| `GET` | `/api/analysis/{id}` | Full analysis report |
| `GET` | `/api/analysis/{id}/status` | Live job status & stage progress |
| `GET` | `/api/analysis/{id}/instruments` | Instrument results |
| `GET` | `/api/analysis/{id}/chords` | Chord progression |
| `GET` | `/api/analysis/{id}/structure` | Song structure |
| `POST` | `/api/analysis/{id}/separate` | Start Demucs stem separation |
| `GET` | `/api/analysis/{id}/stems` | Stem separation status & tracks |
| `GET` | `/api/analysis/{id}/stems/{stem_id}/download` | Download individual WAV stem |
| `GET` | `/api/analysis/{id}/report?format=pdf\|json\|csv` | Download PDF, JSON, or CSV report |
| `GET` | `/api/analysis/{id}/bundle` | Download complete ZIP (PDF + JSON + CSV + WAV stems) |
| `GET` | `/api/history?ids=...` | Recent analyses (optionally filtered by IDs) |
| `DELETE` | `/api/analysis/{id}` | Delete analysis & stems |

---

## 🧪 Running Tests & Builds

### Backend Tests
```bash
cd backend
uv run pytest -v
```

### Frontend Build
```bash
cd frontend
npm run build
```

---

## 📄 License

MIT

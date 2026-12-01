import logging
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac"}


def is_supported_filename(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def probe_audio_metadata(file_path: Path) -> tuple[float, int, int]:
    """Return (duration_seconds, sample_rate, channels) using soundfile or ffprobe."""
    try:
        info = sf.info(str(file_path))
        if info.frames > 0 and info.samplerate > 0:
            return float(info.duration), int(info.samplerate), int(info.channels)
    except Exception:
        pass

    # Fallback via ffprobe for MP3 / M4A / AAC
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=sample_rate,channels,duration",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1",
        str(file_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ValueError(
            f"Unable to read audio metadata for '{file_path.name}'. Ensure the file is a valid audio track."
        )

    sample_rate = 44100
    channels = 2
    duration = 0.0
    for line in proc.stdout.splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if not v or v == "N/A":
            continue
        if k == "sample_rate":
            sample_rate = int(float(v))
        elif k == "channels":
            channels = int(float(v))
        elif k == "duration":
            duration = max(duration, float(v))

    if duration <= 0.0:
        raise ValueError(
            f"Decoded audio '{file_path.name}' appears to have zero duration or no audio stream."
        )
    return duration, sample_rate, channels


def load_audio_mono(file_path: Path, target_sr: int = 22050, max_seconds: float | None = None) -> tuple[np.ndarray, int]:
    """Load audio as float32 mono array using soundfile or ffmpeg fallback."""
    try:
        y, sr = librosa.load(str(file_path), sr=target_sr, mono=True, duration=max_seconds)
        if y.size > 0:
            return y.astype(np.float32), int(sr)
    except Exception as exc:
        logger.info("librosa.load fallback via ffmpeg for %s (%s)", file_path.name, exc)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(file_path),
            "-ac",
            "1",
            "-ar",
            str(target_sr),
        ]
        if max_seconds is not None:
            cmd.extend(["-t", str(max_seconds)])
        cmd.append(tmp.name)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise ValueError(f"FFmpeg could not decode '{file_path.name}': {proc.stderr[-300:]}")
        y, sr = sf.read(tmp.name, dtype="float32")
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        return y.astype(np.float32), int(sr)


def load_audio_stereo(file_path: Path, target_sr: int = 44100, max_seconds: float | None = None) -> tuple[np.ndarray, int]:
    """Load audio as shape (2, N) float32 stereo array for production & Demucs."""
    try:
        data, sr = sf.read(str(file_path), dtype="float32", always_2d=True)
        if max_seconds is not None:
            data = data[: int(max_seconds * sr)]
        if sr != target_sr:
            resampled = [
                librosa.resample(data[:, ch], orig_sr=sr, target_sr=target_sr)
                for ch in range(data.shape[1])
            ]
            data = np.stack(resampled, axis=1)
            sr = target_sr
        if data.shape[1] == 1:
            stereo = np.repeat(data.T, 2, axis=0)
        else:
            stereo = data[:, :2].T
        return stereo.astype(np.float32), int(sr)
    except Exception:
        pass

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(file_path),
            "-ac",
            "2",
            "-ar",
            str(target_sr),
        ]
        if max_seconds is not None:
            cmd.extend(["-t", str(max_seconds)])
        cmd.append(tmp.name)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise ValueError(f"FFmpeg stereo decode failed for '{file_path.name}'.")
        data, sr = sf.read(tmp.name, dtype="float32", always_2d=True)
        return data[:, :2].T.astype(np.float32), int(sr)


def compute_waveform_peaks(y: np.ndarray, num_bins: int = 180) -> list[float]:
    """Compute normalized peak amplitude envelope across num_bins for visualization."""
    if y.size == 0:
        return [0.0] * num_bins
    mono = np.mean(y, axis=0) if y.ndim > 1 else y
    abs_y = np.abs(mono)
    chunks = np.array_split(abs_y, num_bins)
    peaks = [float(np.max(c)) if c.size > 0 else 0.0 for c in chunks]
    max_peak = max(peaks) if peaks else 1.0
    if max_peak <= 1e-8:
        return [0.0] * num_bins
    return [round(p / max_peak, 4) for p in peaks]

import logging
import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".opus", ".webm"}


def is_supported_filename(filename: str) -> bool:
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def _probe_with_pyav(file_path: Path) -> tuple[float, int, int] | None:
    try:
        import av

        with av.open(str(file_path)) as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                return None
            stream = audio_streams[0]
            sample_rate = int(stream.rate or 44100)
            channels = int(stream.channels or 2)
            duration = 0.0
            if container.duration is not None:
                duration = float(container.duration) / 1_000_000.0
            elif stream.duration is not None and stream.time_base is not None:
                duration = float(stream.duration * stream.time_base)
            if duration <= 0.0:
                total_samples = 0
                for frame in container.decode(stream):
                    total_samples += frame.samples
                if total_samples > 0:
                    duration = total_samples / float(sample_rate)
            if duration > 0.0:
                return duration, sample_rate, channels
    except Exception as exc:
        logger.debug("PyAV probe fallback failed for %s: %s", file_path.name, exc)
    return None


def _decode_with_pyav(
    file_path: Path,
    target_sr: int,
    mono: bool,
    max_seconds: float | None = None,
) -> tuple[np.ndarray, int] | None:
    try:
        import av

        layout = "mono" if mono else "stereo"
        resampler = av.AudioResampler(format="flt", layout=layout, rate=target_sr)
        chunks: list[np.ndarray] = []
        max_samples = int(max_seconds * target_sr) if max_seconds is not None else None
        collected = 0

        with av.open(str(file_path)) as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not audio_streams:
                return None
            for frame in container.decode(audio_streams[0]):
                for resampled in resampler.resample(frame):
                    arr = resampled.to_ndarray()
                    # shape: (channels, samples) or (1, samples * channels) for packed flt
                    if arr.ndim == 2 and arr.shape[0] == 1 and not mono:
                        arr = arr.reshape(-1, 2).T
                    elif arr.ndim == 2 and mono and arr.shape[0] > 1:
                        arr = np.mean(arr, axis=0, keepdims=True)
                    chunks.append(arr.astype(np.float32))
                    collected += arr.shape[-1]
                    if max_samples is not None and collected >= max_samples:
                        break
                if max_samples is not None and collected >= max_samples:
                    break

        if not chunks:
            return None
        audio = np.concatenate(chunks, axis=-1)
        if max_samples is not None:
            audio = audio[..., :max_samples]
        if mono:
            return audio.reshape(-1).astype(np.float32), target_sr
        if audio.shape[0] == 1:
            audio = np.repeat(audio, 2, axis=0)
        return audio[:2].astype(np.float32), target_sr
    except Exception as exc:
        logger.debug("PyAV decode fallback failed for %s: %s", file_path.name, exc)
        return None


def probe_audio_metadata(file_path: Path) -> tuple[float, int, int]:
    """Return (duration_seconds, sample_rate, channels) using soundfile, PyAV, or ffprobe."""
    try:
        info = sf.info(str(file_path))
        if info.frames > 0 and info.samplerate > 0:
            return float(info.duration), int(info.samplerate), int(info.channels)
    except Exception:
        pass

    pyav_meta = _probe_with_pyav(file_path)
    if pyav_meta is not None:
        return pyav_meta

    # Fallback via ffprobe for MP3 / M4A / AAC
    try:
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
    except FileNotFoundError as exc:
        raise ValueError(
            f"Unable to read audio metadata for '{file_path.name}'. Codec not supported without FFmpeg."
        ) from exc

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
    """Load audio as float32 mono array using soundfile, PyAV, librosa, or ffmpeg fallback."""
    try:
        info = sf.info(str(file_path))
        if info.samplerate == target_sr:
            frames_to_read = int(max_seconds * target_sr) if max_seconds is not None else -1
            data, sr = sf.read(str(file_path), frames=frames_to_read, dtype="float32", always_2d=True)
            mono = np.mean(data, axis=1)
            if mono.size > 0:
                return mono.astype(np.float32), int(sr)
    except Exception:
        pass

    pyav_res = _decode_with_pyav(file_path, target_sr=target_sr, mono=True, max_seconds=max_seconds)
    if pyav_res is not None and pyav_res[0].size > 0:
        return pyav_res

    try:
        y, sr = librosa.load(str(file_path), sr=target_sr, mono=True, duration=max_seconds)
        if y.size > 0:
            return y.astype(np.float32), int(sr)
    except Exception as exc:
        logger.info("librosa.load fallback for %s (%s)", file_path.name, exc)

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
    # Fast low-memory soundfile path when already at target_sr (e.g. WAV/FLAC)
    try:
        info = sf.info(str(file_path))
        if info.samplerate == target_sr:
            frames_to_read = int(max_seconds * target_sr) if max_seconds is not None else -1
            data, sr = sf.read(str(file_path), frames=frames_to_read, dtype="float32", always_2d=True)
            if data.shape[1] == 1:
                stereo = np.repeat(data.T, 2, axis=0)
            else:
                stereo = data[:, :2].T
            return stereo.astype(np.float32), int(sr)
    except Exception:
        pass

    # Low-memory C-level PyAV decode + resample (avoids double-buffering in Python)
    pyav_res = _decode_with_pyav(file_path, target_sr=target_sr, mono=False, max_seconds=max_seconds)
    if pyav_res is not None and pyav_res[0].size > 0:
        return pyav_res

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


def extract_preview_peaks(file_path: Path, num_bins: int = 180) -> list[float]:
    """Fast waveform peak extraction at native sample rate without full resampling."""
    # 1. Ultra-fast seek-sampled path via soundfile (WAV/FLAC/OGG/MP3)
    try:
        with sf.SoundFile(str(file_path)) as f:
            total_frames = len(f)
            if total_frames > 0:
                window = min(2048, max(256, total_frames // num_bins))
                peaks: list[float] = []
                for i in range(num_bins):
                    pos = int((i / num_bins) * max(0, total_frames - window))
                    f.seek(pos)
                    block = f.read(window, dtype="float32", always_2d=True)
                    peaks.append(float(np.max(np.abs(block))) if block.size > 0 else 0.0)
                max_peak = max(peaks) if peaks else 1.0
                if max_peak <= 1e-8:
                    return [0.0] * num_bins
                return [round(p / max_peak, 4) for p in peaks]
    except Exception:
        pass

    # 2. Fast native-rate PyAV decode (no resampling) for M4A/AAC/MP3/OPUS/WEBM
    try:
        import av

        frame_peaks: list[float] = []
        with av.open(str(file_path)) as container:
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if audio_streams:
                for frame in container.decode(audio_streams[0]):
                    arr = frame.to_ndarray()
                    if arr.size > 0:
                        frame_peaks.append(float(np.max(np.abs(arr))))
        if frame_peaks:
            chunks = np.array_split(np.array(frame_peaks, dtype=np.float32), num_bins)
            peaks = [float(np.max(c)) if c.size > 0 else 0.0 for c in chunks]
            max_peak = max(peaks) if peaks else 1.0
            if max_peak <= 1e-8:
                return [0.0] * num_bins
            return [round(p / max_peak, 4) for p in peaks]
    except Exception as exc:
        logger.debug("PyAV preview peak fallback failed for %s: %s", file_path.name, exc)

    # 3. Last resort: native-rate librosa load without resampling
    y_preview, _ = load_audio_mono(file_path, target_sr=22050, max_seconds=120.0)
    return compute_waveform_peaks(y_preview, num_bins=num_bins)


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

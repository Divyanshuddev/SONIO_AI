import logging
from collections.abc import Callable
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model

from app.audio.decoder import compute_waveform_peaks, load_audio_stereo
from app.core.config import settings

logger = logging.getLogger(__name__)


def select_demucs_device() -> str:
    pref = settings.AI_DEVICE.lower().strip()
    if pref == "cpu":
        return "cpu"
    if torch.cuda.is_available():
        try:
            total_vram = torch.cuda.get_device_properties(0).total_memory
            # Require >= 3.5 GB VRAM for Demucs safely; otherwise run on CPU to avoid OOM
            if total_vram >= int(3.5 * 1024 ** 3) or pref == "cuda":
                return "cuda"
        except Exception:
            pass
    return "cpu"


def run_demucs_separation(
    audio_path: Path,
    output_dir: Path,
    model_name: str = "htdemucs",
    progress_cb: Callable[[int, str], None] | None = None,
) -> list[dict[str, object]]:
    """
    Separate audio into real stems using Demucs (`htdemucs` or `htdemucs_6s`)
    and write WAV stem files to output_dir.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    device = select_demucs_device()
    logger.info("Starting Demucs separation (%s) on device=%s", model_name, device)

    if progress_cb:
        progress_cb(12, f"Loading Demucs model ({model_name}) on {device.upper()}...")

    model = get_model(model_name)
    model.to(device)
    model.eval()

    target_sr = getattr(model, "samplerate", 44100)
    if progress_cb:
        progress_cb(25, "Decoding stereo audio for neural stem separation...")

    stereo, sr = load_audio_stereo(audio_path, target_sr=target_sr)
    duration_seconds = float(stereo.shape[1] / sr)

    ref = stereo.mean(0)
    mean_val = float(ref.mean())
    std_val = float(ref.std()) + 1e-8
    norm_stereo = (stereo - mean_val) / std_val

    wav_tensor = torch.from_numpy(norm_stereo).unsqueeze(0).to(device)

    if progress_cb:
        progress_cb(45, f"Separating {len(model.sources)} stems with {model_name}...")

    with torch.no_grad():
        sources = apply_model(
            model,
            wav_tensor,
            device=device,
            shifts=1,
            split=True,
            overlap=0.25,
            progress=False,
        )[0]

    sources = sources * std_val + mean_val
    sources_np = sources.cpu().numpy()

    if progress_cb:
        progress_cb(85, "Exporting separated WAV stems and computing waveforms...")

    results: list[dict[str, object]] = []
    for idx, stem_name in enumerate(model.sources):
        stem_audio = np.clip(sources_np[idx], -1.0, 1.0)
        stem_path = output_dir / f"{stem_name}.wav"
        # soundfile expects (samples, channels)
        sf.write(str(stem_path), stem_audio.T, sr, subtype="PCM_16")
        peaks = compute_waveform_peaks(stem_audio, num_bins=140)
        results.append(
            {
                "stem_name": stem_name,
                "model_name": model_name,
                "file_path": str(stem_path),
                "file_size_bytes": stem_path.stat().st_size,
                "duration_seconds": round(duration_seconds, 2),
                "waveform_peaks": peaks,
            }
        )

    if progress_cb:
        progress_cb(100, f"Separated {len(results)} stems successfully.")
    return results

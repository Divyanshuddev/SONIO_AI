import logging
from pathlib import Path
from typing import Any

import librosa
import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)
_whisper_model_cache: dict[str, Any] = {}


def _get_whisper_model(model_size: str):
    if model_size not in _whisper_model_cache:
        from faster_whisper import WhisperModel

        _whisper_model_cache[model_size] = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
        )
    return _whisper_model_cache[model_size]


def analyze_vocals(
    audio_path: Path,
    y_harmonic: np.ndarray,
    sr: int,
    duration: float,
) -> dict[str, Any]:
    """
    Detect vocal band prominence, pitch register, vocal activity segments,
    and run faster-whisper transcription when enabled and vocal activity exists.
    Never fabricates lyrics or voice characteristics.
    """
    n_fft = 2048
    hop = 1024
    s_harm = np.abs(librosa.stft(y_harmonic, n_fft=n_fft, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    frame_times = librosa.frames_to_time(np.arange(s_harm.shape[1]), sr=sr, hop_length=hop)

    vocal_mask = (freqs >= 260.0) & (freqs <= 3600.0)
    full_mask = (freqs >= 60.0) & (freqs <= 8000.0)

    vocal_e = np.sqrt(np.mean(s_harm[vocal_mask] ** 2, axis=0) + 1e-12)
    full_e = np.sqrt(np.mean(s_harm[full_mask] ** 2, axis=0) + 1e-12)
    vocal_ratio = vocal_e / np.maximum(full_e, 1e-9)

    flatness = librosa.feature.spectral_flatness(S=s_harm[vocal_mask] + 1e-9)[0]

    # Pitch tracking in human vocal fundamental range
    y_sub = y_harmonic[: min(len(y_harmonic), int(sr * 120))]
    f0 = librosa.yin(y_sub, fmin=85.0, fmax=620.0, sr=sr, frame_length=2048, hop_length=hop)
    f0_pad = np.zeros(s_harm.shape[1], dtype=np.float32)
    copy_len = min(len(f0), len(f0_pad))
    f0_pad[:copy_len] = f0[:copy_len]

    # Vocal activity score per frame: strong mid-band harmonicity + pitched F0 + low flatness
    pitched = (f0_pad >= 90.0) & (f0_pad <= 580.0)
    active_frames = (vocal_ratio >= 0.72) & (flatness <= 0.25) & pitched & (vocal_e >= np.percentile(vocal_e, 35))

    # Group into 0.5s windows for clean segments
    win_frames = max(1, int(0.5 * sr / hop))
    segments: list[dict[str, Any]] = []
    cur_start: float | None = None
    cur_pitches: list[float] = []
    cur_energies: list[float] = []

    norm_e = vocal_e / (float(np.percentile(vocal_e, 95)) + 1e-9)

    for idx in range(0, len(active_frames), win_frames):
        chunk_active = float(np.mean(active_frames[idx : idx + win_frames])) >= 0.4
        t0 = float(frame_times[idx])
        float(frame_times[min(idx + win_frames - 1, len(frame_times) - 1)])
        if chunk_active:
            if cur_start is None:
                cur_start = t0
            p_slice = f0_pad[idx : idx + win_frames]
            valid_p = p_slice[(p_slice >= 90.0) & (p_slice <= 580.0)]
            if valid_p.size > 0:
                cur_pitches.extend(valid_p.tolist())
            cur_energies.append(float(np.mean(norm_e[idx : idx + win_frames])))
        else:
            if cur_start is not None and (t0 - cur_start) >= 0.8:
                mean_p = round(float(np.median(cur_pitches)), 1) if cur_pitches else None
                segments.append(
                    {
                        "start": round(cur_start, 2),
                        "end": round(t0, 2),
                        "energy": round(float(np.mean(cur_energies)), 3),
                        "mean_pitch_hz": mean_p,
                        "approximate_register": _classify_register(mean_p),
                    }
                )
            cur_start = None
            cur_pitches = []
            cur_energies = []

    if cur_start is not None and (duration - cur_start) >= 0.8:
        mean_p = round(float(np.median(cur_pitches)), 1) if cur_pitches else None
        segments.append(
            {
                "start": round(cur_start, 2),
                "end": round(duration, 2),
                "energy": round(float(np.mean(cur_energies)) if cur_energies else 0.5, 3),
                "mean_pitch_hz": mean_p,
                "approximate_register": _classify_register(mean_p),
            }
        )

    active_dur = sum(s["end"] - s["start"] for s in segments)
    presence_ratio = round(float(np.clip(active_dur / max(duration, 1e-3), 0.0, 1.0)), 3)

    all_pitches = [s["mean_pitch_hz"] for s in segments if s["mean_pitch_hz"] is not None]
    pitch_range: tuple[float, float] | None = None
    approx_reg = "Not detected"
    if all_pitches:
        pitch_range = (round(float(min(all_pitches)), 1), round(float(max(all_pitches)), 1))
        approx_reg = _classify_register(float(np.median(all_pitches)))

    # Whisper transcription (real ASR, only when enabled and vocal activity exists)
    lyrics: list[dict[str, Any]] = []
    lyrics_available = False
    lyrics_status = "No clear vocal segments detected for transcription."

    if settings.WHISPER_ENABLED and presence_ratio >= 0.06:
        try:
            model = _get_whisper_model(settings.WHISPER_MODEL_SIZE)
            seg_iter, _info = model.transcribe(
                str(audio_path),
                beam_size=1,
                vad_filter=True,
            )
            for seg in seg_iter:
                txt = seg.text.strip()
                if txt:
                    lyrics.append(
                        {
                            "start": round(float(seg.start), 2),
                            "end": round(float(seg.end), 2),
                            "text": txt,
                            "confidence": round(float(np.clip(np.exp(seg.avg_logprob), 0.05, 0.99)), 3),
                        }
                    )
            if lyrics:
                lyrics_available = True
                lyrics_status = f"Transcribed {len(lyrics)} lyric/speech segments via Whisper ({settings.WHISPER_MODEL_SIZE})."
            else:
                lyrics_status = "Whisper completed but found no intelligible speech/lyrics."
        except Exception as exc:
            logger.warning("Whisper transcription unavailable or failed: %s", exc)
            lyrics_status = (
                "Whisper transcription model unavailable offline or failed to initialize; "
                "no synthetic lyrics were generated."
            )
    elif not settings.WHISPER_ENABLED:
        lyrics_status = "Whisper vocal transcription is disabled via WHISPER_ENABLED=false."

    vocals_detected = bool(lyrics_available or presence_ratio >= 0.12)
    vocal_conf = round(float(np.clip(0.35 + presence_ratio * 0.65, 0.25, 0.94)), 3)

    effects: list[str] = []
    if vocals_detected:
        effects.append("Mid-band presence focus (260 Hz – 3.6 kHz) estimated from harmonic spectrum.")
        if float(np.mean(flatness)) < 0.08:
            effects.append("Smooth harmonic sustain suggests vocal compression or reverb tail.")

    return {
        "vocals_detected": vocals_detected,
        "vocal_presence_ratio": presence_ratio,
        "vocal_activity_confidence": vocal_conf if vocals_detected else round(1.0 - presence_ratio, 3),
        "segments": segments[:40],
        "pitch_range_hz": list(pitch_range) if pitch_range else None,
        "approximate_register": approx_reg,
        "voice_presentation_note": (
            "Voice register is estimated purely from acoustic fundamental frequency (Hz) in the full mix; "
            "gender/identity presentation is intentionally not inferred from unseparated polyphonic mixes."
        ),
        "lead_and_backing_estimate": (
            "Lead vocal activity estimated in centered mid-band; isolated backing vs lead layers require stem separation."
            if vocals_detected
            else "No dominant lead vocal track detected."
        ),
        "harmony_estimate": (
            "Polyphonic vocal harmonies cannot be reliably separated from synth/instrument chords without isolated vocal stems."
        ),
        "vocal_effects_estimates": effects,
        "lyrics_available": lyrics_available,
        "lyrics_status": lyrics_status,
        "lyrics": lyrics,
        "full_lyrics_text": "\n".join(item["text"] for item in lyrics),
    }


def _classify_register(freq_hz: float | None) -> str:
    if freq_hz is None:
        return "Unpitched / Unclear"
    if freq_hz < 165.0:
        return "Low Register (~85–165 Hz)"
    if freq_hz < 290.0:
        return "Mid Register (~165–290 Hz)"
    return "Upper Register (~290–600 Hz)"

from typing import Any

import librosa
import numpy as np


def _extract_active_intervals(
    energies: np.ndarray,
    frame_times: np.ndarray,
    threshold: float,
    min_gap: float = 2.0,
) -> list[dict[str, float]]:
    """Group time frames exceeding threshold into clean [start, end] activity intervals."""
    if energies.size == 0:
        return []
    active = energies >= threshold
    intervals: list[dict[str, float]] = []
    start_t = None
    acc: list[float] = []

    for idx, is_on in enumerate(active):
        t = float(frame_times[idx])
        if is_on:
            if start_t is None:
                start_t = t
            acc.append(float(energies[idx]))
        else:
            if start_t is not None:
                end_t = t
                if intervals and start_t - intervals[-1]["end"] <= min_gap:
                    intervals[-1]["end"] = round(end_t, 2)
                    intervals[-1]["energy"] = round(
                        (intervals[-1]["energy"] + float(np.mean(acc))) / 2.0, 3
                    )
                elif end_t - start_t >= 0.8:
                    intervals.append(
                        {
                            "start": round(start_t, 2),
                            "end": round(end_t, 2),
                            "energy": round(float(np.mean(acc)), 3),
                        }
                    )
                start_t = None
                acc = []

    if start_t is not None:
        end_t = float(frame_times[-1])
        if end_t - start_t >= 0.5:
            intervals.append(
                {
                    "start": round(start_t, 2),
                    "end": round(end_t, 2),
                    "energy": round(float(np.mean(acc)) if acc else 0.5, 3),
                }
            )
    return intervals[:32]


def detect_instruments(
    y: np.ndarray,
    y_harmonic: np.ndarray,
    y_percussive: np.ndarray,
    sr: int,
    duration: float,
) -> tuple[list[dict[str, Any]], str]:
    """
    Detect likely instrument families and percussive elements via multi-band
    harmonic/percussive spectral profiling across ~1.0s analysis windows.
    """
    n_fft = 2048
    hop = 1024
    s_harm = np.abs(librosa.stft(y_harmonic, n_fft=n_fft, hop_length=hop))
    s_perc = np.abs(librosa.stft(y_percussive, n_fft=n_fft, hop_length=hop))
    s_tot = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop))

    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    librosa.frames_to_time(np.arange(s_tot.shape[1]), sr=sr, hop_length=hop)

    # Aggregate into ~1.0s windows for stable interval reporting
    frames_per_win = max(1, round(sr / hop))
    win_count = max(1, s_tot.shape[1] // frames_per_win)

    def band_energy(spec: np.ndarray, f_low: float, f_high: float) -> np.ndarray:
        mask = (freqs >= f_low) & (freqs <= f_high)
        if not np.any(mask):
            return np.zeros(spec.shape[1], dtype=np.float32)
        return np.sqrt(np.mean(spec[mask] ** 2, axis=0) + 1e-12)

    total_e = np.sqrt(np.mean(s_tot ** 2, axis=0) + 1e-12)
    total_ref = float(np.percentile(total_e, 85)) + 1e-9

    # Multi-band signals
    kick_sig = band_energy(s_perc, 38, 115) / total_ref
    snare_sig = band_energy(s_perc, 180, 2600) / total_ref
    hihat_sig = band_energy(s_perc, 4800, 11000) / total_ref

    bass_sig = band_energy(s_harm, 35, 185) / total_ref
    keys_guitar_sig = band_energy(s_harm, 190, 1600) / total_ref
    lead_sig = band_energy(s_harm, 900, 4200) / total_ref

    # Spectral flux on harmonic mid-band distinguishes plucked/keys attacks from sustained pads/strings
    mid_spec = s_harm[(freqs >= 220) & (freqs <= 3200)]
    flux = np.zeros(s_tot.shape[1], dtype=np.float32)
    if mid_spec.shape[1] > 1:
        diff = np.maximum(0.0, np.diff(mid_spec, axis=1))
        flux[1:] = np.mean(diff, axis=0) / (np.mean(mid_spec[:, :-1], axis=0) + 1e-6)

    # Downsample signals into ~1s windows
    def win_mean(arr: np.ndarray) -> np.ndarray:
        chunks = np.array_split(arr, win_count)
        return np.array([float(np.mean(c)) for c in chunks], dtype=np.float32)

    win_times = np.linspace(0.0, duration, win_count, endpoint=False)
    w_kick = win_mean(kick_sig)
    w_snare = win_mean(snare_sig)
    w_hihat = win_mean(hihat_sig)
    w_bass = win_mean(bass_sig)
    w_keys_gtr = win_mean(keys_guitar_sig)
    w_lead = win_mean(lead_sig)
    w_flux = win_mean(flux)

    candidates = [
        {
            "id": "kick_drum",
            "name": "Kick Drum / Low Percussion",
            "family": "Drums & Percussion",
            "signal": w_kick,
            "threshold": 0.24,
            "role": "rhythm",
            "band": "38–115 Hz",
            "notes": "Identified from low-frequency percussive transient energy.",
        },
        {
            "id": "snare_clap",
            "name": "Snare / Mid Percussion",
            "family": "Drums & Percussion",
            "signal": w_snare,
            "threshold": 0.20,
            "role": "rhythm",
            "band": "180–2,600 Hz",
            "notes": "Identified from mid-band percussive bursts and transient crack.",
        },
        {
            "id": "hihat_cymbals",
            "name": "Hi-Hats / Cymbals",
            "family": "Drums & Percussion",
            "signal": w_hihat,
            "threshold": 0.09,
            "role": "rhythm",
            "band": "4,800–11,000 Hz",
            "notes": "Estimated from high-frequency percussive shimmer and metallic transients.",
        },
        {
            "id": "bass",
            "name": "Bass (Electric / Synth Bass)",
            "family": "Bass",
            "signal": w_bass,
            "threshold": 0.26,
            "role": "bass",
            "band": "35–185 Hz",
            "notes": "Estimated from sustained low-frequency harmonic content; electric vs synth bass share overlapping sub spectra.",
        },
        {
            "id": "harmonic_keys_guitar",
            "name": "Chordal Keys / Piano / Guitar Layer",
            "family": "Harmony",
            "signal": w_keys_gtr * np.clip(w_flux * 2.2, 0.35, 1.35),
            "threshold": 0.22,
            "role": "harmony",
            "band": "190–1,600 Hz",
            "notes": "Polyphonic mid-range harmonic attacks consistent with piano, electric piano, or rhythm guitar.",
        },
        {
            "id": "pads_strings",
            "name": "Strings / Synth Pads (Sustained Texture)",
            "family": "Strings / Synth",
            "signal": w_keys_gtr * np.clip(1.15 - w_flux, 0.25, 1.1),
            "threshold": 0.24,
            "role": "harmony",
            "band": "220–3,200 Hz",
            "notes": "Low-flux sustained harmonic beds; acoustic strings and analog synth pads overlap without stem isolation.",
        },
        {
            "id": "lead_melody",
            "name": "Lead Synth / Melodic Instrument",
            "family": "Lead / Melodic",
            "signal": w_lead,
            "threshold": 0.16,
            "role": "melody",
            "band": "900–4,200 Hz",
            "notes": "Prominent upper-mid harmonic presence carrying melodic phrasing or brass/synth leads.",
        },
    ]

    detected: list[dict[str, Any]] = []
    for c in candidates:
        sig = c["signal"]
        mean_val = float(np.mean(sig))
        peak_val = float(np.percentile(sig, 90))
        if peak_val < c["threshold"]:
            continue

        intervals = _extract_active_intervals(sig, win_times, c["threshold"] * 0.8)
        if not intervals:
            continue

        active_dur = sum(iv["end"] - iv["start"] for iv in intervals)
        presence_pct = round(float(np.clip((active_dur / max(duration, 1e-3)) * 100.0, 1.0, 100.0)), 1)
        conf = round(float(np.clip(0.45 + (mean_val / max(c["threshold"], 1e-3)) * 0.22, 0.42, 0.91)), 3)

        detected.append(
            {
                "id": c["id"],
                "name": c["name"],
                "family": c["family"],
                "confidence": conf,
                "is_estimate": True,
                "estimation_method": "HPSS + multi-band spectral flux profiling",
                "role": c["role"],
                "frequency_band_hz": c["band"],
                "presence_percentage": presence_pct,
                "intervals": intervals,
                "notes": c["notes"],
            }
        )

    detected.sort(key=lambda item: item["confidence"], reverse=True)
    note = (
        "Instrument detections are acoustic family estimates computed from harmonic/percussive "
        "separation, frequency-band energy, and spectral flux. Timbrally similar instruments "
        "(e.g., synth pad vs string ensemble, or electric vs acoustic guitar) are grouped honestly "
        "rather than guessed."
    )
    return detected, note

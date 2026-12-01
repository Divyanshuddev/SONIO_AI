from typing import Any

import librosa
import numpy as np


def analyze_rhythm(y: np.ndarray, y_percussive: np.ndarray, sr: int, duration: float) -> dict[str, Any]:
    """Analyze BPM, beats, downbeat grouping, swing, local tempo drift, and onset curve."""
    hop_length = 512
    onset_env = librosa.onset.onset_strength(y=y_percussive, sr=sr, hop_length=hop_length)
    tempo, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=hop_length, trim=False
    )
    bpm = float(np.atleast_1d(tempo)[0]) if np.size(tempo) > 0 else 120.0
    if bpm <= 0 or not np.isfinite(bpm):
        bpm = 120.0

    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop_length)
    beat_positions = [round(float(t), 3) for t in beat_times if t <= duration]

    # Estimate beat stability & tempo confidence via inter-beat interval consistency
    if len(beat_positions) >= 4:
        ibis = np.diff(beat_positions)
        median_ibi = float(np.median(ibis))
        cv = float(np.std(ibis) / max(median_ibi, 1e-6))
        tempo_stability = round(float(np.clip(1.0 - cv * 2.2, 0.2, 0.99)), 3)
    else:
        tempo_stability = 0.45

    # Estimate 4/4 vs 3/4 meter from periodic onset energy at bar boundaries
    time_signature = "4/4"
    ts_confidence = 0.65
    downbeats: list[float] = []

    if len(beat_positions) >= 8:
        beat_strengths = onset_env[np.clip(beat_frames[: len(beat_positions)], 0, len(onset_env) - 1)]
        score_4 = float(np.mean(beat_strengths[::4])) / max(float(np.mean(beat_strengths)), 1e-6)
        score_3 = float(np.mean(beat_strengths[::3])) / max(float(np.mean(beat_strengths)), 1e-6)
        if score_3 > score_4 * 1.12:
            time_signature = "3/4"
            ts_confidence = round(float(np.clip(0.55 + (score_3 - score_4), 0.5, 0.88)), 2)
            downbeats = [beat_positions[i] for i in range(0, len(beat_positions), 3)]
        else:
            time_signature = "4/4"
            ts_confidence = round(float(np.clip(0.62 + max(0.0, score_4 - score_3), 0.55, 0.92)), 2)
            downbeats = [beat_positions[i] for i in range(0, len(beat_positions), 4)]
    elif beat_positions:
        downbeats = [beat_positions[0]]

    # Onset density & swing estimate
    onset_frames = librosa.onset.onset_detect(
        onset_envelope=onset_env, sr=sr, hop_length=hop_length, backtrack=False
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr, hop_length=hop_length)
    onset_density = round(float(len(onset_times) / max(duration, 1e-3)), 2)

    # Swing ratio estimation: inspect where off-beat onsets fall inside each beat interval
    swing_ratios: list[float] = []
    if len(beat_positions) >= 4 and len(onset_times) >= 8:
        for idx in range(len(beat_positions) - 1):
            b0, b1 = beat_positions[idx], beat_positions[idx + 1]
            span = b1 - b0
            if span <= 0.15:
                continue
            mid_onsets = onset_times[(onset_times > b0 + 0.25 * span) & (onset_times < b1 - 0.15 * span)]
            if mid_onsets.size > 0:
                rel = float((mid_onsets[0] - b0) / span)
                swing_ratios.append(rel)

    avg_swing = round(float(np.mean(swing_ratios)), 3) if swing_ratios else 0.5
    if avg_swing >= 0.58:
        groove_feel = "Swung / Triplet Feel"
    elif avg_swing <= 0.44:
        groove_feel = "Pushed / Syncopated"
    else:
        groove_feel = "Straight / Quantized Grid"

    # Rhythmic / local tempo variations across 12-second chunks
    rhythmic_changes: list[dict[str, float]] = []
    if len(beat_positions) >= 8:
        window_sec = 12.0
        t_cursor = 0.0
        while t_cursor < duration - 6.0:
            local_beats = [b for b in beat_positions if t_cursor <= b < t_cursor + window_sec]
            if len(local_beats) >= 4:
                local_ibi = float(np.median(np.diff(local_beats)))
                if local_ibi > 0.15:
                    local_bpm = round(60.0 / local_ibi, 1)
                    delta = round(local_bpm - bpm, 1)
                    if abs(delta) >= 2.5:
                        rhythmic_changes.append(
                            {
                                "timestamp": round(t_cursor, 1),
                                "local_bpm": local_bpm,
                                "delta_bpm": delta,
                            }
                        )
            t_cursor += window_sec

    # Downsampled energy & onset curve for timeline chart (~90 points)
    rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
    times = librosa.frames_to_time(np.arange(len(onset_env)), sr=sr, hop_length=hop_length)
    sample_count = min(90, len(onset_env))
    indices = np.linspace(0, max(0, len(onset_env) - 1), sample_count, dtype=int) if sample_count > 0 else []
    max_onset = float(np.max(onset_env)) if np.max(onset_env) > 0 else 1.0
    max_rms = float(np.max(rms)) if np.max(rms) > 0 else 1.0

    energy_curve = [
        {
            "time": round(float(times[i]), 2),
            "onset_strength": round(float(onset_env[i] / max_onset), 3),
            "rms": round(float(rms[min(i, len(rms) - 1)] / max_rms), 3),
        }
        for i in indices
    ]

    return {
        "bpm": round(bpm, 1),
        "tempo_stability": tempo_stability,
        "time_signature": time_signature,
        "time_signature_confidence": ts_confidence,
        "time_signature_note": (
            "Time signature is estimated from periodic beat-accent energy (4/4 vs 3/4); "
            "complex odd meters (5/4, 7/8) may map to nearest regular pulse."
        ),
        "beat_count": len(beat_positions),
        "beat_positions": beat_positions,
        "downbeats": downbeats,
        "onset_density_per_sec": onset_density,
        "swing_ratio": avg_swing,
        "groove_feel": groove_feel,
        "rhythmic_changes": rhythmic_changes[:12],
        "energy_curve": energy_curve,
    }

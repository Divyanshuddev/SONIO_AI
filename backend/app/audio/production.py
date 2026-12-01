from typing import Any

import librosa
import numpy as np


def analyze_production(
    y_mono: np.ndarray,
    y_stereo: np.ndarray,
    sr_mono: int,
    sr_stereo: int,
    features: dict[str, Any],
) -> dict[str, Any]:
    """
    Estimate mix/production characteristics (stereo width, panning, reverb decay,
    delay echo cues, compression/crest factor, saturation, 7-band EQ balance, layering).
    All values are labeled as acoustic estimates from the rendered mix.
    """
    eps = 1e-9

    # Stereo width & L/R panning balance
    left = y_stereo[0]
    right = y_stereo[1]
    mid = 0.5 * (left + right)
    side = 0.5 * (left - right)

    rms_l = float(np.sqrt(np.mean(left ** 2) + eps))
    rms_r = float(np.sqrt(np.mean(right ** 2) + eps))
    rms_mid = float(np.sqrt(np.mean(mid ** 2) + eps))
    rms_side = float(np.sqrt(np.mean(side ** 2) + eps))

    stereo_width_index = round(float(np.clip(rms_side / max(rms_mid, eps), 0.0, 1.0)), 3)
    if stereo_width_index < 0.08:
        width_label = "Mono / Narrow Center"
    elif stereo_width_index < 0.28:
        width_label = "Balanced Stereo"
    elif stereo_width_index < 0.52:
        width_label = "Wide Stereo Image"
    else:
        width_label = "Ultra-Wide / Heavy Side Content"

    panning_balance = round(float(np.clip((rms_r - rms_l) / max(rms_r + rms_l, eps), -1.0, 1.0)), 3)
    if abs(panning_balance) < 0.04:
        panning_label = "Centered L/R Balance"
    elif panning_balance < 0:
        panning_label = f"Slightly Left-Weighted ({abs(panning_balance):.2f})"
    else:
        panning_label = f"Slightly Right-Weighted ({panning_balance:.2f})"

    # Reverb RT60-like decay estimate from RMS decay after transient peaks
    onset_env = librosa.onset.onset_strength(y=y_mono, sr=sr_mono, hop_length=512)
    rms = features["rms"]
    hop_sec = 512 / sr_mono
    decay_times: list[float] = []
    peaks = np.where(onset_env > np.percentile(onset_env, 88))[0]
    for p in peaks[:30]:
        if p + 20 >= len(rms):
            continue
        start_val = float(rms[p])
        if start_val <= 1e-5:
            continue
        tail = rms[p : min(len(rms), p + int(2.5 / hop_sec))]
        below = np.where(tail <= start_val * 0.25)[0]
        if below.size > 0:
            decay_times.append(float(below[0]) * hop_sec * 2.2)

    est_rt60 = round(float(np.clip(np.median(decay_times) if decay_times else 0.65, 0.15, 3.8)), 2)
    reverb_score = round(float(np.clip((est_rt60 - 0.15) / 2.2, 0.05, 0.96)), 3)
    if est_rt60 < 0.45:
        reverb_char = "Dry / Tight Room Acoustics"
    elif est_rt60 < 1.1:
        reverb_char = "Controlled Studio Ambience / Plate"
    else:
        reverb_char = "Lush / Long Spatial Reverb Tail"

    # Delay echo detection via onset envelope autocorrelation (80ms - 650ms)
    ac = librosa.autocorrelate(onset_env - np.mean(onset_env), max_size=int(0.8 / hop_sec))
    min_lag = max(1, int(0.08 / hop_sec))
    max_lag = min(len(ac) - 1, int(0.65 / hop_sec))
    delay_detected = False
    est_delay_ms = None
    delay_char = "No prominent rhythmic slap/echo peak isolated in full mix."
    if max_lag > min_lag and ac[0] > 1e-6:
        ac_norm = ac / ac[0]
        seg = ac_norm[min_lag:max_lag]
        best_idx = int(np.argmax(seg))
        if float(seg[best_idx]) > 0.32:
            delay_detected = True
            est_delay_ms = round((min_lag + best_idx) * hop_sec * 1000.0, 1)
            delay_char = f"Periodic echo/delay correlation detected around ~{est_delay_ms} ms."

    # Compression & dynamics estimate
    crest = features["crest_factor_db"]
    dyn = features["dynamic_range_db"]
    if crest < 8.0 and dyn < 7.0:
        comp_char = "Heavily Compressed / Brickwall Mastered"
    elif crest < 12.5:
        comp_char = "Modern Controlled Bus Compression"
    else:
        comp_char = "Open Dynamic Mix / Light Compression"

    # Saturation / harmonic density estimate
    flatness = features["mean_flatness"]
    sat_index = round(float(np.clip(1.0 - flatness * 4.5 if crest < 12 else 0.38, 0.1, 0.95)), 3)
    if crest < 9.0 and features["mean_centroid_hz"] > 2300:
        sat_char = "Warm / Driven Harmonic Saturation"
    elif flatness > 0.08:
        sat_char = "Crisp / Bright High-Frequency Density"
    else:
        sat_char = "Clean / Low Harmonic Distortion"

    # 7-band EQ profile (sampled on up to 60s window at n_fft=2048 to keep RAM low)
    y_eq = y_mono[: min(len(y_mono), sr_mono * 60)]
    stft_pow = np.abs(librosa.stft(y_eq, n_fft=2048, hop_length=1024)) ** 2
    freqs = librosa.fft_frequencies(sr=sr_mono, n_fft=2048)
    bands = [
        ("Sub Bass", 20, 60),
        ("Bass", 60, 250),
        ("Low-Mid", 250, 500),
        ("Mid", 500, 2000),
        ("Upper-Mid", 2000, 4000),
        ("Presence", 4000, 8000),
        ("Brilliance", 8000, min(11000, sr_mono // 2)),
    ]
    raw_band_vals = []
    for name, f0, f1 in bands:
        mask = (freqs >= f0) & (freqs < f1)
        val = float(np.mean(stft_pow[mask])) if np.any(mask) else 1e-12
        raw_band_vals.append((name, f0, f1, max(val, 1e-12)))

    total_band_sum = sum(v[3] for v in raw_band_vals) + eps
    max_band_db = max(10.0 * np.log10(v[3]) for v in raw_band_vals)
    eq_profile = [
        {
            "band": name,
            "range_hz": f"{f0}–{f1} Hz",
            "energy_db": round(float(10.0 * np.log10(val) - max_band_db), 2),
            "relative_pct": round(float(val / total_band_sum * 100.0), 1),
        }
        for name, f0, f1, val in raw_band_vals
    ]

    # Layering density from spectral bandwidth & flatness
    layer_score = round(
        float(np.clip((features["mean_bandwidth_hz"] / 3400.0) * 0.65 + (1.0 - flatness) * 0.25, 0.15, 0.96)),
        3,
    )
    layer_summary = (
        "Dense multi-layered arrangement spanning sub to brilliance bands."
        if layer_score >= 0.65
        else "Focused mid-density arrangement with clear frequency separation."
        if layer_score >= 0.4
        else "Minimal / intimate arrangement with open headroom."
    )

    notes = [
        f"Stereo width index {stereo_width_index:.2f} ({width_label}).",
        f"Crest factor {crest:.1f} dB and {dyn:.1f} dB dynamic range indicate {comp_char.lower()}.",
        f"Estimated spectral centroid at {features['mean_centroid_hz']:.0f} Hz.",
    ]

    return {
        "disclaimer": (
            "All production and mixing parameters are acoustic estimates computed from the final "
            "stereo/mono mix because original DAW session stems and plugin chains are unavailable."
        ),
        "stereo_width_index": stereo_width_index,
        "stereo_width_label": width_label,
        "panning_balance": panning_balance,
        "panning_label": panning_label,
        "reverb_estimate": {
            "score": reverb_score,
            "estimated_rt60_sec": est_rt60,
            "character": reverb_char,
        },
        "delay_estimate": {
            "detected": delay_detected,
            "estimated_delay_ms": est_delay_ms,
            "character": delay_char,
        },
        "compression_estimate": {
            "crest_factor_db": crest,
            "dynamic_range_db": dyn,
            "character": comp_char,
        },
        "saturation_distortion_estimate": {
            "harmonic_distortion_index": sat_index,
            "spectral_flatness": flatness,
            "character": sat_char,
        },
        "eq_profile": eq_profile,
        "layering_density_score": layer_score,
        "layering_summary": layer_summary,
        "instrument_processing_notes": notes,
    }

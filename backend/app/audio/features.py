from typing import Any

import librosa
import numpy as np


def _chunked_hpss(y: np.ndarray, sr: int, n_fft: int = 1024, hop_length: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    """Run HPSS in 60s chunks so peak memory stays small on 512 MB containers."""
    chunk_len = max(sr * 60, n_fft * 4)
    if y.size <= chunk_len:
        stft_c = librosa.stft(y, n_fft=n_fft, hop_length=hop_length)
        mh, mp = librosa.decompose.hpss(np.abs(stft_c), kernel_size=11, mask=True)
        yh = librosa.istft(stft_c * mh, n_fft=n_fft, hop_length=hop_length, length=len(y)).astype(np.float32)
        del mh
        yp = librosa.istft(stft_c * mp, n_fft=n_fft, hop_length=hop_length, length=len(y)).astype(np.float32)
        del stft_c, mp
        return yh, yp

    y_harm = np.empty_like(y, dtype=np.float32)
    y_perc = np.empty_like(y, dtype=np.float32)
    for start in range(0, y.size, chunk_len):
        end = min(y.size, start + chunk_len)
        seg = y[start:end]
        if seg.size < n_fft:
            y_harm[start:end] = seg
            y_perc[start:end] = 0.0
            continue
        stft_c = librosa.stft(seg, n_fft=n_fft, hop_length=hop_length)
        mh, mp = librosa.decompose.hpss(np.abs(stft_c), kernel_size=11, mask=True)
        y_harm[start:end] = librosa.istft(stft_c * mh, n_fft=n_fft, hop_length=hop_length, length=seg.size).astype(np.float32)
        del mh
        y_perc[start:end] = librosa.istft(stft_c * mp, n_fft=n_fft, hop_length=hop_length, length=seg.size).astype(np.float32)
        del stft_c, mp
    return y_harm, y_perc


def extract_core_features(y: np.ndarray, sr: int) -> dict[str, Any]:
    """Extract real spectral, harmonic/percussive, loudness, and dynamic range features."""
    eps = 1e-9
    hop_length = 1024
    n_fft = 1024

    y_harmonic, y_percussive = _chunked_hpss(y, sr, n_fft=n_fft, hop_length=hop_length)
    mag_spec = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop_length))

    rms = librosa.feature.rms(S=mag_spec, frame_length=n_fft, hop_length=hop_length)[0]
    rms_db = 20.0 * np.log10(np.maximum(rms, eps))
    integrated_rms = float(np.sqrt(np.mean(np.square(y)) + eps))
    integrated_db = float(20.0 * np.log10(max(integrated_rms, eps)))
    # Approximate LUFS calibration relative to full scale
    lufs_approx = round(integrated_db - 0.691, 2)

    peak_amp = float(np.max(np.abs(y))) if y.size else 0.0
    peak_db = round(float(20.0 * np.log10(max(peak_amp, eps))), 2)
    crest_factor_db = round(max(0.0, peak_db - integrated_db), 2)

    active_db = rms_db[rms > np.percentile(rms, 15)] if rms.size > 10 else rms_db
    if active_db.size >= 4:
        dynamic_range_db = round(
            float(np.percentile(active_db, 95) - np.percentile(active_db, 10)), 2
        )
    else:
        dynamic_range_db = round(crest_factor_db, 2)

    spectral_centroid = librosa.feature.spectral_centroid(S=mag_spec, sr=sr, n_fft=n_fft)[0]
    spectral_rolloff = librosa.feature.spectral_rolloff(S=mag_spec, sr=sr, n_fft=n_fft)[0]
    spectral_bandwidth = librosa.feature.spectral_bandwidth(S=mag_spec, sr=sr, n_fft=n_fft)[0]
    spectral_flatness = librosa.feature.spectral_flatness(S=mag_spec)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y, frame_length=n_fft, hop_length=hop_length)[0]
    mel_spec = librosa.feature.melspectrogram(S=np.square(mag_spec), sr=sr, n_fft=n_fft)
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(mel_spec), sr=sr, n_mfcc=13)
    del mag_spec, mel_spec

    harm_energy = float(np.mean(np.square(y_harmonic)))
    perc_energy = float(np.mean(np.square(y_percussive)))
    total_hp = harm_energy + perc_energy + eps
    percussive_ratio = perc_energy / total_hp

    # Energy level 0..1 calibrated from loudness & onset energy
    energy_norm = float(np.clip((integrated_db + 36.0) / 28.0, 0.05, 0.99))

    return {
        "y_harmonic": y_harmonic,
        "y_percussive": y_percussive,
        "rms": rms,
        "mfcc": mfcc,
        "spectral_centroid": spectral_centroid,
        "hop_length": hop_length,
        "integrated_lufs_approx": lufs_approx,
        "peak_db": peak_db,
        "crest_factor_db": crest_factor_db,
        "dynamic_range_db": dynamic_range_db,
        "energy_level": round(energy_norm, 3),
        "percussive_ratio": round(percussive_ratio, 3),
        "mean_centroid_hz": round(float(np.mean(spectral_centroid)), 1),
        "mean_rolloff_hz": round(float(np.mean(spectral_rolloff)), 1),
        "mean_bandwidth_hz": round(float(np.mean(spectral_bandwidth)), 1),
        "mean_flatness": round(float(np.mean(spectral_flatness)), 4),
        "mean_zcr": round(float(np.mean(zcr)), 4),
    }


def estimate_genre_and_mood(
    features: dict[str, Any],
    bpm: float,
    scale_type: str,
    sub_bass_ratio: float,
) -> tuple[str, float, str, str, float]:
    """Heuristic acoustic genre & mood estimation from measurable signal traits."""
    energy = features["energy_level"]
    perc = features["percussive_ratio"]
    centroid = features["mean_centroid_hz"]
    dyn = features["dynamic_range_db"]
    features["mean_flatness"]

    if perc > 0.42 and sub_bass_ratio > 0.25 and 118 <= bpm <= 145:
        genre = "Electronic / Dance"
        conf = 0.68
    elif perc > 0.45 and 80 <= bpm <= 112 and sub_bass_ratio > 0.22:
        genre = "Hip-Hop / Trap / Beat-Driven"
        conf = 0.64
    elif perc < 0.18 and dyn > 12.0 and centroid < 2100:
        genre = "Ambient / Classical / Acoustic"
        conf = 0.66
    elif perc > 0.32 and centroid > 2400 and dyn < 10.5 and bpm >= 105:
        genre = "Rock / Indie / Alt-Pop"
        conf = 0.60
    elif 90 <= bpm <= 130 and energy > 0.48:
        genre = "Pop / Synth-Pop / Contemporary"
        conf = 0.58
    else:
        genre = "Instrumental / Fusion / Crossover"
        conf = 0.52

    genre_note = (
        "Estimated from acoustic tempo, percussive ratio, spectral brightness, "
        "sub-bass weight, and dynamic range (heuristic estimate, not ID3 metadata)."
    )

    # Mood & valence estimate
    valence = 0.52
    if scale_type == "major":
        valence += 0.18
    else:
        valence -= 0.18
    if bpm >= 115:
        valence += 0.08
    elif bpm <= 82:
        valence -= 0.08
    if centroid > 2200:
        valence += 0.06
    valence = round(float(np.clip(valence, 0.1, 0.95)), 2)

    if energy >= 0.68 and valence >= 0.55:
        mood = "Energetic & Uplifting"
    elif energy >= 0.68 and valence < 0.55:
        mood = "Intense & Driving"
    elif energy < 0.42 and valence >= 0.55:
        mood = "Warm & Relaxed"
    elif energy < 0.42 and valence < 0.55:
        mood = "Melancholic & Atmospheric"
    elif valence >= 0.55:
        mood = "Groovy & Balanced"
    else:
        mood = "Moody & Introspective"

    return genre, conf, genre_note, mood, valence

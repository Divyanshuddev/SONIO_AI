from typing import Any

import librosa
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks


def analyze_song_structure(
    y: np.ndarray,
    sr: int,
    duration: float,
    beat_positions: list[float],
    instruments: list[dict[str, Any]],
    *,
    rms: np.ndarray | None = None,
    mfcc: np.ndarray | None = None,
    chroma: np.ndarray | None = None,
    centroid: np.ndarray | None = None,
) -> dict[str, Any]:
    """Detect song sections using MFCC/chroma novelty curve and RMS energy transitions."""
    hop = 1024
    if rms is None:
        rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    if mfcc is None:
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop)
    if chroma is None:
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    if centroid is None:
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop)[0]
    n_frames = min(rms.size, mfcc.shape[1], chroma.shape[1], centroid.size)
    rms = rms[:n_frames]
    mfcc = mfcc[:, :n_frames]
    chroma = chroma[:, :n_frames]
    centroid = centroid[:n_frames]
    frame_times = librosa.frames_to_time(np.arange(n_frames), sr=sr, hop_length=hop)

    # Combine normalized MFCC & chroma deltas into a timbral/harmonic novelty curve
    feats = np.vstack([
        librosa.util.normalize(mfcc, axis=1),
        librosa.util.normalize(chroma, axis=1),
    ])
    delta = np.zeros(feats.shape[1], dtype=np.float32)
    if feats.shape[1] > 1:
        delta[1:] = np.linalg.norm(np.diff(feats, axis=1), axis=0)
    smooth_novelty = gaussian_filter1d(delta, sigma=max(2.0, sr / hop * 1.2))

    # Pick boundaries spaced at least ~8 seconds apart (proportional for short tracks)
    min_section_sec = max(4.0, min(10.0, duration * 0.14))
    min_dist_frames = max(1, int(min_section_sec * sr / hop))

    boundaries: list[float] = [0.0]
    if duration > min_section_sec * 1.5:
        peaks, _ = find_peaks(
            smooth_novelty,
            distance=min_dist_frames,
            prominence=float(np.std(smooth_novelty) * 0.45),
        )
        for p in peaks:
            t = float(frame_times[p])
            if min_section_sec <= t <= duration - min_section_sec:
                # Snap to nearest beat if available
                if beat_positions:
                    nearest = min(beat_positions, key=lambda b: abs(b - t))
                    if abs(nearest - t) <= 1.2:
                        t = nearest
                if t - boundaries[-1] >= min_section_sec * 0.85:
                    boundaries.append(round(t, 2))

    boundaries.append(round(duration, 2))

    # Compute section metrics
    raw_sections: list[dict[str, Any]] = []
    max_rms = float(np.percentile(rms, 95)) if rms.size else 1.0
    max_rms = max(max_rms, 1e-6)

    for idx in range(len(boundaries) - 1):
        t0 = boundaries[idx]
        t1 = boundaries[idx + 1]
        mask = (frame_times >= t0) & (frame_times < t1)
        if not np.any(mask):
            continue
        sec_energy = round(float(np.clip(np.mean(rms[mask]) / max_rms, 0.05, 1.0)), 3)
        sec_bright = round(float(np.mean(centroid[mask])), 1)

        # Find instruments active during this section
        active_insts: list[str] = []
        for inst in instruments:
            overlap = any(
                min(iv["end"], t1) - max(iv["start"], t0) >= 0.4
                for iv in inst.get("intervals", [])
            )
            if overlap:
                active_insts.append(inst["name"])

        dom_role = "Full Mix" if len(active_insts) >= 4 else "Sparse / Transitional"
        if not active_insts:
            dom_role = "Atmospheric / Minimal"

        raw_sections.append(
            {
                "id": f"sec-{idx + 1}",
                "start": round(t0, 2),
                "end": round(t1, 2),
                "duration": round(t1 - t0, 2),
                "energy": sec_energy,
                "spectral_brightness_hz": sec_bright,
                "dominant_instruments": active_insts[:4],
                "dominant_role": dom_role,
            }
        )

    # Label sections intelligently from energy arc & position
    energies = [s["energy"] for s in raw_sections] or [0.5]
    high_thresh = float(np.percentile(energies, 68))
    low_thresh = float(np.percentile(energies, 32))

    verse_num = 1
    chorus_num = 1
    for idx, sec in enumerate(raw_sections):
        prev_e = raw_sections[idx - 1]["energy"] if idx > 0 else sec["energy"]
        sec["energy_delta"] = round(sec["energy"] - prev_e, 3)

        if idx == 0 and len(raw_sections) >= 3 and sec["energy"] <= low_thresh + 0.12:
            sec["label"] = "Intro"
        elif idx == len(raw_sections) - 1 and len(raw_sections) >= 3 and sec["energy"] <= prev_e:
            sec["label"] = "Outro"
        elif sec["energy"] >= high_thresh:
            if sec["energy_delta"] >= 0.18:
                sec["label"] = f"Chorus / Drop {chorus_num}"
            else:
                sec["label"] = f"Chorus {chorus_num}"
            chorus_num += 1
        elif idx > 0 and idx < len(raw_sections) - 1 and sec["energy"] > prev_e + 0.08:
            sec["label"] = "Pre-Chorus"
        elif idx >= len(raw_sections) // 2 and sec["energy"] <= low_thresh + 0.08:
            sec["label"] = "Bridge"
        elif not any("Vocals" in name for name in sec["dominant_instruments"]) and sec["energy"] > low_thresh:
            sec["label"] = f"Verse / Groove {verse_num}"
            verse_num += 1
        else:
            sec["label"] = f"Verse {verse_num}"
            verse_num += 1

    peak_sec = max(raw_sections, key=lambda s: s["energy"]) if raw_sections else None
    energy_arc = (
        f"Peaks during {peak_sec['label']} ({peak_sec['start']}s–{peak_sec['end']}s)"
        if peak_sec
        else "Uniform energy profile"
    )
    summary = (
        f"Segmented into {len(raw_sections)} structural sections from acoustic novelty and energy shifts."
    )

    return {
        "sections": raw_sections,
        "section_count": len(raw_sections),
        "arrangement_summary": summary,
        "energy_arc": energy_arc,
    }

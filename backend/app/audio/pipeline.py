import gc
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from app.audio.decoder import (
    compute_waveform_peaks,
    load_audio_mono,
    load_audio_stereo,
    probe_audio_metadata,
)
from app.audio.features import estimate_genre_and_mood, extract_core_features
from app.audio.instruments import detect_instruments
from app.audio.production import analyze_production
from app.audio.rhythm import analyze_rhythm
from app.audio.structure import analyze_song_structure
from app.audio.theory import analyze_music_theory
from app.audio.vocals import analyze_vocals
from app.core.config import settings

ANALYSIS_STAGES = [
    ("decoding", "Decoding audio"),
    ("extracting_features", "Extracting audio features"),
    ("detecting_instruments", "Detecting instruments"),
    ("analyzing_rhythm", "Analyzing rhythm"),
    ("detecting_key_and_chords", "Detecting key and chords"),
    ("identifying_structure", "Identifying song structure"),
    ("analyzing_vocals", "Analyzing vocals"),
    ("generating_report", "Generating final report"),
]


def build_initial_stage_details() -> list[dict[str, Any]]:
    return [
        {
            "stage": key,
            "label": label,
            "status": "pending",
            "message": "Waiting in queue...",
            "started_at": None,
            "completed_at": None,
        }
        for key, label in ANALYSIS_STAGES
    ]


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def run_full_analysis_pipeline(
    *,
    analysis_id: str,
    audio_id: str,
    filename: str,
    file_path: Path,
    created_at: str,
    progress_callback: Callable[[str, int, list[dict[str, Any]]], None],
) -> dict[str, Any]:
    """Execute the real end-to-end MIR & AI audio analysis pipeline with stage updates."""
    stages = build_initial_stage_details()

    def mark_stage(idx: int, status: str, message: str, progress: int) -> None:
        now = _utc_now()
        if status == "in_progress":
            stages[idx]["started_at"] = now
        elif status in ("completed", "failed"):
            stages[idx]["completed_at"] = now
        stages[idx]["status"] = status
        stages[idx]["message"] = message
        progress_callback(stages[idx]["stage"], progress, stages)

    # 1. Decoding audio (configurable SR/window for low-RAM hosts; full duration still probed)
    mark_stage(0, "in_progress", "Loading and decoding audio waveform...", 8)
    duration, orig_sr, orig_channels = probe_audio_metadata(file_path)
    analysis_duration = min(duration, float(settings.MAX_ANALYSIS_SECONDS))
    y_mono, sr_mono = load_audio_mono(
        file_path,
        target_sr=settings.ANALYSIS_SAMPLE_RATE,
        max_seconds=float(settings.MAX_ANALYSIS_SECONDS),
    )
    waveform_peaks = compute_waveform_peaks(y_mono, num_bins=180)
    mark_stage(0, "completed", f"Decoded {duration:.1f}s ({orig_sr} Hz, {orig_channels}ch).", 15)

    # 2. Extracting audio features
    mark_stage(1, "in_progress", "Computing HPSS, spectral envelope, loudness, and MFCCs...", 24)
    features = extract_core_features(y_mono, sr_mono)
    mark_stage(1, "completed", f"Peak {features['peak_db']} dBFS, dynamic range {features['dynamic_range_db']} dB.", 32)

    # 3. Detecting instruments
    mark_stage(2, "in_progress", "Profiling harmonic/percussive frequency bands & transients...", 40)
    instruments, inst_note = detect_instruments(
        y_mono, features["y_harmonic"], features["y_percussive"], sr_mono, analysis_duration
    )
    mark_stage(2, "completed", f"Identified {len(instruments)} acoustic instrument layers.", 48)

    # 4. Analyzing rhythm
    mark_stage(3, "in_progress", "Tracking tempo, beats, downbeats, and groove swing...", 56)
    rhythm = analyze_rhythm(y_mono, features["y_percussive"], sr_mono, analysis_duration)
    features.pop("y_percussive", None)
    mark_stage(3, "completed", f"Tempo {rhythm['bpm']} BPM ({rhythm['time_signature']}).", 62)

    # 5. Detecting key and chords
    mark_stage(4, "in_progress", "Computing CQT chroma, key signature, chords, and melody...", 68)
    theory_res = analyze_music_theory(
        features["y_harmonic"], sr_mono, rhythm["beat_positions"], analysis_duration
    )
    mark_stage(
        4,
        "completed",
        f"Estimated key {theory_res['key_name']} {theory_res['scale_type']}.",
        74,
    )

    # 6. Identifying song structure (reuse precomputed RMS, MFCC, chroma, centroid)
    mark_stage(5, "in_progress", "Segmenting song sections via timbral novelty & energy...", 78)
    structure = analyze_song_structure(
        y_mono,
        sr_mono,
        analysis_duration,
        rhythm["beat_positions"],
        instruments,
        rms=features["rms"],
        mfcc=features["mfcc"],
        chroma=theory_res["chroma"],
        centroid=features["spectral_centroid"],
    )
    mark_stage(5, "completed", f"Segmented into {structure['section_count']} sections.", 83)
    theory_res.pop("chroma", None)
    features.pop("mfcc", None)
    features.pop("spectral_centroid", None)

    # 7. Analyzing vocals
    mark_stage(6, "in_progress", "Analyzing vocal band prominence & Whisper transcription...", 88)
    vocals = analyze_vocals(file_path, features["y_harmonic"], sr_mono, analysis_duration)
    features.pop("y_harmonic", None)
    gc.collect()
    if vocals["vocals_detected"]:
        instruments.append(
            {
                "id": "vocals",
                "name": "Lead / Harmonic Vocals",
                "family": "Vocals",
                "confidence": vocals["vocal_activity_confidence"],
                "is_estimate": True,
                "estimation_method": "Vocal-band harmonicity + pitch register"
                + (" + Whisper ASR" if vocals["lyrics_available"] else ""),
                "role": "vocals",
                "frequency_band_hz": "260–3,600 Hz",
                "presence_percentage": round(vocals["vocal_presence_ratio"] * 100.0, 1),
                "intervals": [
                    {"start": s["start"], "end": s["end"], "energy": s["energy"]}
                    for s in vocals["segments"]
                ],
                "notes": vocals["voice_presentation_note"],
            }
        )
    mark_stage(6, "completed", vocals["lyrics_status"], 93)

    # 8. Generating final report (25s stereo window keeps peak RAM well under 512 MB)
    mark_stage(7, "in_progress", "Estimating production mix characteristics & assembling report...", 97)
    y_stereo, sr_stereo = load_audio_stereo(file_path, target_sr=22050, max_seconds=25.0)
    production = analyze_production(y_mono, y_stereo, sr_mono, sr_stereo, features)
    del y_stereo
    gc.collect()
    genre, genre_conf, genre_note, mood, valence = estimate_genre_and_mood(
        features, rhythm["bpm"], theory_res["scale_type"], theory_res["sub_bass_ratio"]
    )

    energy_lvl = features["energy_level"]
    energy_label = "High" if energy_lvl >= 0.68 else "Moderate" if energy_lvl >= 0.4 else "Low / Calm"

    completed_at = _utc_now()
    report = {
        "analysis_id": analysis_id,
        "audio_id": audio_id,
        "filename": filename,
        "created_at": created_at,
        "completed_at": completed_at,
        "analysis_engine_notes": [
            "MIR pipeline powered by Librosa, SciPy, NumPy, and SoundFile.",
            "Chords, melody, bassline, instruments, genre, and mix traits are acoustic estimates — not ground-truth MIDI or session stems.",
            "For true isolated tracks, run Demucs neural stem separation in the Stem Separation tab.",
        ],
        "waveform_peaks": waveform_peaks,
        "general": {
            "duration_seconds": round(duration, 2),
            "sample_rate": orig_sr,
            "channels": orig_channels,
            "estimated_genre": genre,
            "genre_confidence": genre_conf,
            "genre_note": genre_note,
            "musical_mood": mood,
            "mood_valence": valence,
            "energy_level": energy_lvl,
            "energy_label": energy_label,
            "tempo_bpm": rhythm["bpm"],
            "tempo_confidence": rhythm["tempo_stability"],
            "musical_key": theory_res["key_name"],
            "scale_type": theory_res["scale_type"],
            "key_confidence": theory_res["key_confidence"],
            "time_signature": rhythm["time_signature"],
            "time_signature_confidence": rhythm["time_signature_confidence"],
            "integrated_loudness_lufs_approx": features["integrated_lufs_approx"],
            "peak_db": features["peak_db"],
            "dynamic_range_db": features["dynamic_range_db"],
            "crest_factor_db": features["crest_factor_db"],
        },
        "instruments": instruments,
        "instrument_detection_note": inst_note,
        "music_theory": theory_res["music_theory"],
        "rhythm": rhythm,
        "structure": structure,
        "vocals": vocals,
        "production": production,
    }

    mark_stage(7, "completed", "Analysis report ready.", 100)
    return report

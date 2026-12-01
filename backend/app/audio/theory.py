from typing import Any

import librosa
import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Krumhansl-Schmuckler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

MAJOR_INTERVALS = [0, 2, 4, 5, 7, 9, 11]
MINOR_INTERVALS = [0, 2, 3, 5, 7, 8, 10]


def _build_chord_templates() -> list[tuple[str, str, int, np.ndarray]]:
    templates: list[tuple[str, str, int, np.ndarray]] = []
    qualities = {
        "": [0, 4, 7],
        "m": [0, 3, 7],
        "7": [0, 4, 7, 10],
        "maj7": [0, 4, 7, 11],
        "m7": [0, 3, 7, 10],
        "sus4": [0, 5, 7],
    }
    for root_idx, root in enumerate(NOTE_NAMES):
        for q_suffix, intervals in qualities.items():
            vec = np.zeros(12, dtype=np.float32)
            for iv in intervals:
                vec[(root_idx + iv) % 12] = 1.0
            vec /= np.linalg.norm(vec)
            quality_label = {
                "": "Major",
                "m": "Minor",
                "7": "Dominant 7th",
                "maj7": "Major 7th",
                "m7": "Minor 7th",
                "sus4": "Suspended 4th",
            }[q_suffix]
            templates.append((f"{root}{q_suffix}", quality_label, root_idx, vec))
    return templates


CHORD_TEMPLATES = _build_chord_templates()


def _roman_numeral(chord_root: int, key_root: int, chord_quality: str, key_scale: str) -> str:
    degree = (chord_root - key_root) % 12
    major_map = {0: "I", 2: "II", 4: "III", 5: "IV", 7: "V", 9: "VI", 11: "VII"}
    minor_map = {0: "I", 2: "II", 3: "III", 5: "IV", 7: "V", 8: "VI", 10: "VII"}
    lookup = major_map if key_scale == "major" else minor_map
    numeral = lookup.get(degree)
    if not numeral:
        numeral = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"][degree]
    if "Minor" in chord_quality:
        return numeral.lower()
    return numeral


def analyze_music_theory(
    y_harmonic: np.ndarray,
    sr: int,
    beat_positions: list[float],
    duration: float,
) -> dict[str, Any]:
    """Estimate key, scale, chord progression timeline, melody contour, and bassline."""
    hop_length = 1024
    chunk_len = sr * 60
    if y_harmonic.size <= chunk_len:
        chroma = librosa.feature.chroma_cqt(y=y_harmonic, sr=sr, hop_length=hop_length)
    else:
        chroma_parts = [
            librosa.feature.chroma_cqt(
                y=y_harmonic[s : min(y_harmonic.size, s + chunk_len)],
                sr=sr,
                hop_length=hop_length,
            )
            for s in range(0, y_harmonic.size, chunk_len)
            if min(y_harmonic.size, s + chunk_len) - s >= hop_length * 2
        ]
        chroma = np.hstack(chroma_parts) if chroma_parts else librosa.feature.chroma_cqt(y=y_harmonic, sr=sr, hop_length=hop_length)
    chroma_sum = np.mean(chroma, axis=1)
    if np.linalg.norm(chroma_sum) > 0:
        chroma_norm = chroma_sum / np.linalg.norm(chroma_sum)
    else:
        chroma_norm = chroma_sum

    # Key detection via Krumhansl-Schmuckler correlation
    best_corr = -1.0
    second_corr = -1.0
    best_root = 0
    best_scale = "major"

    for root in range(12):
        maj_rot = np.roll(MAJOR_PROFILE, root)
        min_rot = np.roll(MINOR_PROFILE, root)
        c_maj = float(np.corrcoef(chroma_norm, maj_rot)[0, 1]) if np.std(chroma_norm) > 0 else 0.0
        c_min = float(np.corrcoef(chroma_norm, min_rot)[0, 1]) if np.std(chroma_norm) > 0 else 0.0
        for scale_name, corr in (("major", c_maj), ("minor", c_min)):
            if corr > best_corr:
                second_corr = best_corr
                best_corr = corr
                best_root = root
                best_scale = scale_name
            elif corr > second_corr:
                second_corr = corr

    key_name = NOTE_NAMES[best_root]
    key_conf = round(float(np.clip(0.5 + (best_corr - max(second_corr, 0.0)) * 1.4, 0.42, 0.96)), 3)
    intervals = MAJOR_INTERVALS if best_scale == "major" else MINOR_INTERVALS
    scale_notes = [NOTE_NAMES[(best_root + iv) % 12] for iv in intervals]

    # Beat-synchronous chord estimation
    if len(beat_positions) >= 2:
        step_times = beat_positions + ([duration] if beat_positions[-1] < duration - 0.2 else [])
    else:
        step_times = list(np.arange(0.0, max(duration, 1.0), 1.0)) + [duration]

    frame_times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop_length)
    raw_chords: list[dict[str, Any]] = []

    for idx in range(len(step_times) - 1):
        t0 = float(step_times[idx])
        t1 = float(step_times[idx + 1])
        if t1 <= t0 + 0.05:
            continue
        mask = (frame_times >= t0) & (frame_times < t1)
        if not np.any(mask):
            continue
        vec = np.mean(chroma[:, mask], axis=1)
        norm = np.linalg.norm(vec)
        if norm <= 1e-6:
            continue
        vec_n = vec / norm

        best_score = -1.0
        best_chord = ("N", "No Chord", 0)
        for name, qual, r_idx, tmpl in CHORD_TEMPLATES:
            score = float(np.dot(vec_n, tmpl))
            if score > best_score:
                best_score = score
                best_chord = (name, qual, r_idx)

        raw_chords.append(
            {
                "chord": best_chord[0],
                "root": NOTE_NAMES[best_chord[2]],
                "quality": best_chord[1],
                "root_idx": best_chord[2],
                "start": round(t0, 2),
                "end": round(t1, 2),
                "confidence": round(float(np.clip(best_score, 0.25, 0.96)), 3),
            }
        )

    # Merge consecutive identical chords
    merged_chords: list[dict[str, Any]] = []
    for ch in raw_chords:
        if merged_chords and merged_chords[-1]["chord"] == ch["chord"]:
            prev = merged_chords[-1]
            prev["end"] = ch["end"]
            prev["duration"] = round(prev["end"] - prev["start"], 2)
            prev["confidence"] = round((prev["confidence"] + ch["confidence"]) / 2.0, 3)
        else:
            merged_chords.append(
                {
                    "chord": ch["chord"],
                    "root": ch["root"],
                    "quality": ch["quality"],
                    "start": ch["start"],
                    "end": ch["end"],
                    "duration": round(ch["end"] - ch["start"], 2),
                    "confidence": ch["confidence"],
                    "roman_numeral": _roman_numeral(
                        ch["root_idx"], best_root, ch["quality"], best_scale
                    ),
                }
            )

    # Top unique chord sequence summary
    top_romans: list[str] = []
    for item in merged_chords:
        if not top_romans or top_romans[-1] != item["roman_numeral"]:
            top_romans.append(item["roman_numeral"])
        if len(top_romans) >= 8:
            break
    harmonic_summary = " → ".join(top_romans) if top_romans else "Insufficient harmonic frames"

    # Melodic contour extraction (limit to first 90s for responsive processing)
    y_analysis = y_harmonic[: min(len(y_harmonic), int(sr * 90))]
    f0_mel = librosa.yin(y_analysis, fmin=130.0, fmax=1200.0, sr=sr, frame_length=2048, hop_length=1024)
    mel_times = librosa.frames_to_time(np.arange(len(f0_mel)), sr=sr, hop_length=1024)
    valid_mel_mask = np.isfinite(f0_mel) & (f0_mel >= 135.0) & (f0_mel <= 1150.0)
    mel_freqs = f0_mel[valid_mel_mask]

    mel_notes: list[dict[str, Any]] = []
    if mel_freqs.size > 0:
        mel_midi = librosa.hz_to_midi(mel_freqs)
        low_note = librosa.midi_to_note(int(np.percentile(mel_midi, 10)), octave=True)
        high_note = librosa.midi_to_note(int(np.percentile(mel_midi, 90)), octave=True)
        median_note = librosa.midi_to_note(int(np.median(mel_midi)), octave=True)
        span_semitones = float(np.percentile(mel_midi, 90) - np.percentile(mel_midi, 10))
        contour = (
            "Wide expressive melodic range"
            if span_semitones >= 14
            else "Balanced stepwise & leaping melody"
            if span_semitones >= 7
            else "Compact motif-driven melodic contour"
        )
        # Quantize consecutive frames into estimated note events
        1024 / sr
        last_midi = None
        note_start = 0.0
        for idx, is_val in enumerate(valid_mel_mask):
            if not is_val:
                if last_midi is not None and (mel_times[idx] - note_start) >= 0.14:
                    mel_notes.append(
                        {
                            "note": librosa.midi_to_note(last_midi, octave=True),
                            "midi": int(last_midi),
                            "frequency_hz": round(float(librosa.midi_to_hz(last_midi)), 1),
                            "start": round(float(note_start), 2),
                            "duration": round(float(mel_times[idx] - note_start), 2),
                            "source": "melody",
                        }
                    )
                last_midi = None
                continue
            m = round(librosa.hz_to_midi(f0_mel[idx]))
            if last_midi is None or abs(m - last_midi) >= 1:
                if last_midi is not None and (mel_times[idx] - note_start) >= 0.14:
                    mel_notes.append(
                        {
                            "note": librosa.midi_to_note(last_midi, octave=True),
                            "midi": int(last_midi),
                            "frequency_hz": round(float(librosa.midi_to_hz(last_midi)), 1),
                            "start": round(float(note_start), 2),
                            "duration": round(float(mel_times[idx] - note_start), 2),
                            "source": "melody",
                        }
                    )
                last_midi = m
                note_start = float(mel_times[idx])
        mel_density = round(len(mel_notes) / max(min(duration, 90.0), 1.0), 2)
    else:
        low_note = "N/A"
        high_note = "N/A"
        median_note = "N/A"
        contour = "No isolated monophonic lead pitch detected."
        mel_density = 0.0

    # Bassline tracking (32 Hz - 200 Hz)
    f0_bass = librosa.yin(y_analysis, fmin=32.7, fmax=200.0, sr=sr, frame_length=4096, hop_length=2048)
    bass_times = librosa.frames_to_time(np.arange(len(f0_bass)), sr=sr, hop_length=2048)
    valid_bass = np.isfinite(f0_bass) & (f0_bass >= 35.0) & (f0_bass <= 195.0)
    bass_freqs = f0_bass[valid_bass]

    # Sub-bass energy ratio from STFT
    stft_mag = np.abs(librosa.stft(y_analysis, n_fft=2048, hop_length=1024))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    sub_energy = float(np.mean(stft_mag[freqs <= 160.0] ** 2)) if np.any(freqs <= 160.0) else 0.0
    total_energy = float(np.mean(stft_mag ** 2)) + 1e-9
    sub_bass_ratio = round(float(np.clip(sub_energy / total_energy, 0.0, 1.0)), 3)

    bass_notes: list[dict[str, Any]] = []
    if bass_freqs.size > 0:
        bass_midi = librosa.hz_to_midi(bass_freqs)
        b_low = librosa.midi_to_note(int(np.percentile(bass_midi, 10)), octave=True)
        b_high = librosa.midi_to_note(int(np.percentile(bass_midi, 90)), octave=True)
        root_counts = np.bincount(np.round(bass_midi).astype(int) % 12, minlength=12)
        dom_bass_root = NOTE_NAMES[int(np.argmax(root_counts))]
        bass_std = float(np.std(bass_midi))
        movement = (
            "Active melodic / walking bassline"
            if bass_std >= 4.2
            else "Root-locked / groove-anchored bassline"
        )
        last_b = None
        b_start = 0.0
        for idx, is_val in enumerate(valid_bass):
            if not is_val:
                if last_b is not None and (bass_times[idx] - b_start) >= 0.18:
                    bass_notes.append(
                        {
                            "note": librosa.midi_to_note(last_b, octave=True),
                            "midi": int(last_b),
                            "frequency_hz": round(float(librosa.midi_to_hz(last_b)), 1),
                            "start": round(float(b_start), 2),
                            "duration": round(float(bass_times[idx] - b_start), 2),
                            "source": "bassline",
                        }
                    )
                last_b = None
                continue
            bm = round(librosa.hz_to_midi(f0_bass[idx]))
            if last_b is None or abs(bm - last_b) >= 1:
                if last_b is not None and (bass_times[idx] - b_start) >= 0.18:
                    bass_notes.append(
                        {
                            "note": librosa.midi_to_note(last_b, octave=True),
                            "midi": int(last_b),
                            "frequency_hz": round(float(librosa.midi_to_hz(last_b)), 1),
                            "start": round(float(b_start), 2),
                            "duration": round(float(bass_times[idx] - b_start), 2),
                            "source": "bassline",
                        }
                    )
                last_b = bm
                b_start = float(bass_times[idx])
    else:
        b_low = "N/A"
        b_high = "N/A"
        dom_bass_root = key_name
        movement = "Minimal low-register harmonic bass detected"

    return {
        "key_name": key_name,
        "scale_type": best_scale,
        "key_confidence": key_conf,
        "sub_bass_ratio": sub_bass_ratio,
        "chroma": chroma,
        "music_theory": {
            "transcription_disclaimer": (
                "Estimated audio transcription derived from CQT chroma profiles and YIN "
                "monophonic pitch tracking — not ground-truth MIDI or isolated session stems."
            ),
            "key_signature": f"{key_name} {best_scale.capitalize()}",
            "scale_identification": f"{key_name} {'Natural Minor' if best_scale == 'minor' else 'Major'} (Ionian/Aeolian)",
            "scale_notes": scale_notes,
            "harmonic_progression_summary": harmonic_summary,
            "chord_progression": merged_chords[:120],
            "melodic_analysis": {
                "pitch_range_low": low_note,
                "pitch_range_high": high_note,
                "median_note": median_note,
                "contour_description": contour,
                "melodic_density_notes_per_sec": mel_density,
                "estimated_notes": mel_notes[:60],
            },
            "bassline_analysis": {
                "lowest_note": b_low,
                "highest_note": b_high,
                "dominant_root": dom_bass_root,
                "movement_style": movement,
                "sub_bass_energy_ratio": sub_bass_ratio,
                "estimated_notes": bass_notes[:60],
            },
        },
    }

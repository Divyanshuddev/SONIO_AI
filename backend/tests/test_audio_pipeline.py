from pathlib import Path

import numpy as np
import soundfile as sf

from app.audio.pipeline import run_full_analysis_pipeline


def _generate_musical_wav(path: Path, sr: int = 22050, duration: float = 6.0) -> None:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    # C major arpeggio + bass + kick impulse every 0.5s (120 BPM)
    freqs = [261.63, 329.63, 392.00, 523.25]
    melody = np.zeros_like(t)
    for idx, f in enumerate(freqs):
        mask = ((t * 2).astype(int) % 4) == idx
        melody += mask * 0.25 * np.sin(2 * np.pi * f * t)

    bass = 0.22 * np.sin(2 * np.pi * 65.41 * t)
    kick = np.zeros_like(t)
    for beat_t in np.arange(0, duration, 0.5):
        i0 = int(beat_t * sr)
        length = min(int(0.12 * sr), len(t) - i0)
        if length > 0:
            bt = np.arange(length) / sr
            kick[i0 : i0 + length] += 0.4 * np.sin(2 * np.pi * 60 * bt) * np.exp(-24 * bt)

    stereo = np.stack([melody + bass + kick, melody * 0.9 + bass + kick], axis=1)
    sf.write(str(path), np.clip(stereo, -0.95, 0.95), sr)


def test_real_audio_pipeline_runs_end_to_end(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.WHISPER_ENABLED", False)
    wav_path = tmp_path / "test_c_major.wav"
    _generate_musical_wav(wav_path)

    seen_stages = []

    def cb(stage, pct, details):
        seen_stages.append((stage, pct))

    report = run_full_analysis_pipeline(
        analysis_id="test-analysis-1",
        audio_id="test-audio-1",
        filename="test_c_major.wav",
        file_path=wav_path,
        created_at="2026-11-30T00:00:00Z",
        progress_callback=cb,
    )

    assert report["general"]["duration_seconds"] >= 5.9
    assert report["general"]["tempo_bpm"] > 0
    assert report["general"]["musical_key"] in {
        "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"
    }
    assert len(report["waveform_peaks"]) == 180
    assert len(report["instruments"]) >= 1
    assert len(report["structure"]["sections"]) >= 1
    assert len(report["production"]["eq_profile"]) == 7
    assert seen_stages[-1][1] == 100

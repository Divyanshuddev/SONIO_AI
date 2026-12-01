export type AnalysisStatus = "queued" | "processing" | "completed" | "failed";

export interface StageDetail {
  stage: string;
  label: string;
  status: "pending" | "in_progress" | "completed" | "failed" | "skipped";
  message: string;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface AudioUploadResponse {
  audio_id: string;
  filename: string;
  original_name: string;
  content_type: string;
  file_size_bytes: number;
  duration_seconds: number;
  sample_rate: number;
  channels: number;
  waveform_peaks: number[];
  stream_url: string;
  expires_at: string;
}

export interface GeneralSongInfo {
  duration_seconds: number;
  sample_rate: number;
  channels: number;
  estimated_genre: string;
  genre_confidence: number;
  genre_note: string;
  musical_mood: string;
  mood_valence: number;
  energy_level: number;
  energy_label: string;
  tempo_bpm: number;
  tempo_confidence: number;
  musical_key: string;
  scale_type: "major" | "minor" | string;
  key_confidence: number;
  time_signature: string;
  time_signature_confidence: number;
  integrated_loudness_lufs_approx: number;
  peak_db: number;
  dynamic_range_db: number;
  crest_factor_db: number;
}

export interface InstrumentInterval {
  start: number;
  end: number;
  energy: number;
}

export interface DetectedInstrument {
  id: string;
  name: string;
  family: string;
  confidence: number;
  is_estimate: boolean;
  estimation_method: string;
  role: "melody" | "harmony" | "rhythm" | "bass" | "vocals" | "texture" | string;
  frequency_band_hz: string;
  presence_percentage: number;
  intervals: InstrumentInterval[];
  notes: string;
}

export interface ChordEvent {
  chord: string;
  root: string;
  quality: string;
  start: number;
  end: number;
  duration: number;
  confidence: number;
  roman_numeral: string;
}

export interface NoteEvent {
  note: string;
  midi: number;
  frequency_hz: number;
  start: number;
  duration: number;
  source: "melody" | "bassline";
}

export interface MusicTheoryAnalysis {
  transcription_disclaimer: string;
  key_signature: string;
  scale_identification: string;
  scale_notes: string[];
  harmonic_progression_summary: string;
  chord_progression: ChordEvent[];
  melodic_analysis: {
    pitch_range_low: string;
    pitch_range_high: string;
    median_note: string;
    contour_description: string;
    melodic_density_notes_per_sec: number;
    estimated_notes: NoteEvent[];
  };
  bassline_analysis: {
    lowest_note: string;
    highest_note: string;
    dominant_root: string;
    movement_style: string;
    sub_bass_energy_ratio: number;
    estimated_notes: NoteEvent[];
  };
}

export interface RhythmAnalysis {
  bpm: number;
  tempo_stability: number;
  time_signature: string;
  time_signature_note: string;
  beat_count: number;
  beat_positions: number[];
  downbeats: number[];
  onset_density_per_sec: number;
  swing_ratio: number;
  groove_feel: string;
  rhythmic_changes: { timestamp: number; local_bpm: number; delta_bpm: number }[];
  energy_curve: { time: number; onset_strength: number; rms: number }[];
}

export interface StructureSection {
  id: string;
  label: string;
  start: number;
  end: number;
  duration: number;
  energy: number;
  energy_delta: number;
  dominant_role: string;
  dominant_instruments: string[];
  spectral_brightness_hz: number;
}

export interface SongStructureAnalysis {
  sections: StructureSection[];
  section_count: number;
  arrangement_summary: string;
  energy_arc: string;
}

export interface VocalSegment {
  start: number;
  end: number;
  energy: number;
  mean_pitch_hz: number | null;
  approximate_register: string;
}

export interface LyricSegment {
  start: number;
  end: number;
  text: string;
  confidence: number;
}

export interface VocalAnalysis {
  vocals_detected: boolean;
  vocal_presence_ratio: number;
  vocal_activity_confidence: number;
  segments: VocalSegment[];
  pitch_range_hz: [number, number] | null;
  approximate_register: string;
  voice_presentation_note: string;
  lead_and_backing_estimate: string;
  harmony_estimate: string;
  vocal_effects_estimates: string[];
  lyrics_available: boolean;
  lyrics_status: string;
  lyrics: LyricSegment[];
  full_lyrics_text: string;
}

export interface EqBand {
  band: string;
  range_hz: string;
  energy_db: number;
  relative_pct: number;
}

export interface ProductionAnalysis {
  disclaimer: string;
  stereo_width_index: number;
  stereo_width_label: string;
  panning_balance: number;
  panning_label: string;
  reverb_estimate: {
    score: number;
    estimated_rt60_sec: number;
    character: string;
  };
  delay_estimate: {
    detected: boolean;
    estimated_delay_ms: number | null;
    character: string;
  };
  compression_estimate: {
    crest_factor_db: number;
    dynamic_range_db: number;
    character: string;
  };
  saturation_distortion_estimate: {
    harmonic_distortion_index: number;
    spectral_flatness: number;
    character: string;
  };
  eq_profile: EqBand[];
  layering_density_score: number;
  layering_summary: string;
  instrument_processing_notes: string[];
}

export interface StemTrack {
  id: string;
  analysis_id: string;
  model_name: string;
  stem_name: string;
  file_size_bytes: number;
  duration_seconds: number;
  waveform_peaks: number[];
  stream_url: string;
  download_url: string;
}

export interface StemJobState {
  status: "idle" | "queued" | "processing" | "completed" | "failed" | "unavailable";
  model_name: string;
  progress: number;
  message: string;
  stems: StemTrack[];
}

export interface AnalysisReport {
  analysis_id: string;
  audio_id: string;
  filename: string;
  created_at: string;
  completed_at: string;
  analysis_engine_notes: string[];
  waveform_peaks: number[];
  general: GeneralSongInfo;
  instruments: DetectedInstrument[];
  instrument_detection_note: string;
  music_theory: MusicTheoryAnalysis;
  rhythm: RhythmAnalysis;
  structure: SongStructureAnalysis;
  vocals: VocalAnalysis;
  production: ProductionAnalysis;
}

export interface AnalysisJob {
  analysis_id: string;
  audio_id: string;
  filename: string;
  duration_seconds: number;
  file_size_bytes: number;
  stream_url: string;
  status: AnalysisStatus;
  current_stage: string;
  progress: number;
  stage_details: StageDetail[];
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
  report?: AnalysisReport | null;
  stem_state?: StemJobState | null;
}

export interface HistoryItem {
  analysis_id: string;
  audio_id: string;
  filename: string;
  duration_seconds: number;
  file_size_bytes: number;
  status: AnalysisStatus;
  progress: number;
  tempo_bpm?: number | null;
  musical_key?: string | null;
  estimated_genre?: string | null;
  created_at: string;
  completed_at?: string | null;
}

export interface SystemCapabilities {
  open_source: boolean;
  auth_required: boolean;
  database_mode?: "neon-postgres" | "sqlite";
  storage_mode: "local";
  demucs_available: boolean;
  demucs_models: string[];
  whisper_available: boolean;
  essentia_available: boolean;
  max_upload_mb: number;
  supported_formats: string[];
}

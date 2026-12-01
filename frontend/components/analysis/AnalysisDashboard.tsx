"use client";

import React, { useState } from "react";
import {
  Activity,
  Archive,
  AudioWaveform,
  Disc3,
  FileJson,
  FileSpreadsheet,
  FileText,
  Gauge,
  Info,
  Layers,
  Mic,
  Music2,
  Sliders,
  Sparkles,
} from "lucide-react";
import { AudioPlayer } from "@/components/audio/AudioPlayer";
import { StemMixer } from "@/components/analysis/StemMixer";
import { useStudio } from "@/components/providers/StudioProvider";
import { api } from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { AnalysisJob } from "@/types/analysis";

type TabId =
  | "overview"
  | "instruments"
  | "theory"
  | "rhythm"
  | "structure"
  | "vocals"
  | "production"
  | "stems";

const TABS: { id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "overview", label: "Overview", icon: Disc3 },
  { id: "instruments", label: "Instruments", icon: Music2 },
  { id: "theory", label: "Music Theory", icon: Sparkles },
  { id: "rhythm", label: "Rhythm", icon: Activity },
  { id: "structure", label: "Song Structure", icon: AudioWaveform },
  { id: "vocals", label: "Vocals", icon: Mic },
  { id: "production", label: "Production", icon: Sliders },
  { id: "stems", label: "Stem Separation", icon: Layers },
];

const SECTION_COLORS = [
  "#8B5CF6",
  "#06B6D4",
  "#22C55E",
  "#EC4899",
  "#F59E0B",
  "#6366F1",
  "#14B8A6",
];

interface AnalysisDashboardProps {
  job: AnalysisJob;
}

export function AnalysisDashboard({ job }: AnalysisDashboardProps) {
  const { capabilities } = useStudio();
  const report = job.report!;
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [currentTime, setCurrentTime] = useState(0);
  const [seekTrigger, setSeekTrigger] = useState<{ time: number; seq: number } | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const jumpTo = (timeSec: number) => {
    setSeekTrigger((prev) => ({ time: timeSec, seq: (prev?.seq ?? 0) + 1 }));
  };

  const handleExport = async (fmt: "pdf" | "json" | "csv" | "zip") => {
    setExporting(fmt);
    setExportError(null);
    try {
      if (fmt === "zip") {
        await api.downloadBundle(job.analysis_id);
      } else {
        await api.downloadReport(job.analysis_id, fmt);
      }
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  const { general, instruments, music_theory, rhythm, structure, vocals, production } = report;

  return (
    <div className="space-y-6">
      {/* Sticky Header + Export Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-[#06B6D4]">
            <span className="rounded-full border border-[#22C55E]/40 bg-[#22C55E]/15 px-2.5 py-0.5 text-[#22C55E]">
              ANALYSIS COMPLETE
            </span>
            <span className="text-[#94A3B8]">ID: {job.analysis_id.slice(0, 12)}</span>
          </div>
          <h1 className="mt-2 text-2xl sm:text-3xl font-bold tracking-tight text-[#F8FAFC]">
            {report.filename}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => handleExport("zip")}
            disabled={exporting !== null}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-3.5 py-2 text-xs font-semibold text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/20 hover:opacity-90 disabled:opacity-50"
          >
            <Archive className="h-4 w-4" />
            {exporting === "zip" ? "Bundling..." : "Download All (ZIP)"}
          </button>
          <button
            type="button"
            onClick={() => handleExport("pdf")}
            disabled={exporting !== null}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#252A3A] bg-[#151824] px-3.5 py-2 text-xs font-medium text-[#F8FAFC] hover:border-[#8B5CF6] disabled:opacity-50"
          >
            <FileText className="h-4 w-4 text-[#8B5CF6]" />
            {exporting === "pdf" ? "Generating..." : "Export PDF"}
          </button>
          <button
            type="button"
            onClick={() => handleExport("json")}
            disabled={exporting !== null}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#252A3A] bg-[#151824] px-3.5 py-2 text-xs font-medium text-[#F8FAFC] hover:border-[#06B6D4] disabled:opacity-50"
          >
            <FileJson className="h-4 w-4 text-[#06B6D4]" />
            JSON
          </button>
          <button
            type="button"
            onClick={() => handleExport("csv")}
            disabled={exporting !== null}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#252A3A] bg-[#151824] px-3.5 py-2 text-xs font-medium text-[#F8FAFC] hover:border-[#22C55E] disabled:opacity-50"
          >
            <FileSpreadsheet className="h-4 w-4 text-[#22C55E]" />
            CSV
          </button>
        </div>
      </div>

      {exportError && (
        <div className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-sm text-[#EF4444]">
          {exportError}
        </div>
      )}

      {/* Master Audio Player */}
      <AudioPlayer
        src={job.stream_url}
        title={report.filename}
        waveformPeaks={report.waveform_peaks}
        durationHint={general.duration_seconds}
        currentTime={currentTime}
        onTimeUpdate={setCurrentTime}
        seekTrigger={seekTrigger}
      />

      {/* 8-Tab Navigation */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1 border-b border-[#252A3A]">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex shrink-0 items-center gap-2 rounded-t-xl border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
                active
                  ? "border-[#8B5CF6] bg-[#151824] text-[#F8FAFC]"
                  : "border-transparent text-[#94A3B8] hover:bg-[#10121A] hover:text-[#F8FAFC]"
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? "text-[#06B6D4]" : ""}`} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: OVERVIEW */}
      {activeTab === "overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <MetricCard label="Tempo (BPM)" value={`${general.tempo_bpm}`} sub={`Stability ${Math.round(general.tempo_confidence * 100)}%`} accent="#8B5CF6" />
            <MetricCard label="Key & Scale" value={`${general.musical_key} ${general.scale_type}`} sub={`Conf ${Math.round(general.key_confidence * 100)}%`} accent="#06B6D4" />
            <MetricCard label="Time Signature" value={general.time_signature} sub={`Conf ${Math.round(general.time_signature_confidence * 100)}%`} accent="#22C55E" />
            <MetricCard label="Duration" value={formatTime(general.duration_seconds)} sub={`${general.sample_rate} Hz · ${general.channels}ch`} accent="#F8FAFC" />
            <MetricCard label="Est. Genre" value={general.estimated_genre} sub={`Conf ${Math.round(general.genre_confidence * 100)}%`} />
            <MetricCard label="Musical Mood" value={general.musical_mood} sub={`Valence ${Math.round(general.mood_valence * 100)}%`} />
            <MetricCard label="Energy Level" value={`${Math.round(general.energy_level * 100)}%`} sub={general.energy_label} />
            <MetricCard label="Loudness / Range" value={`${general.integrated_loudness_lufs_approx} LUFS`} sub={`DR ${general.dynamic_range_db} dB`} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Energy Visualization */}
            <div className="studio-card p-5 lg:col-span-2">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-base font-semibold text-[#F8FAFC]">
                    Track Energy & Onset Dynamics
                  </h3>
                  <p className="text-xs text-[#94A3B8]">
                    Click any bar to seek playback to that moment
                  </p>
                </div>
                <Gauge className="h-4 w-4 text-[#06B6D4]" />
              </div>

              <div className="h-40 flex items-end gap-1 rounded-xl border border-[#252A3A] bg-[#08090D] p-3">
                {rhythm.energy_curve.map((pt, i) => {
                  const isNear = Math.abs(pt.time - currentTime) < Math.max(1.2, general.duration_seconds / 60);
                  return (
                    <button
                      key={i}
                      type="button"
                      onClick={() => jumpTo(pt.time)}
                      title={`${formatTime(pt.time)} — RMS ${Math.round(pt.rms * 100)}%`}
                      className="flex-1 h-full flex items-end group"
                    >
                      <div
                        className="w-full rounded-t transition-all group-hover:opacity-100"
                        style={{
                          height: `${Math.max(8, pt.rms * 100)}%`,
                          background: isNear
                            ? "#06B6D4"
                            : "linear-gradient(180deg, #8B5CF6 0%, rgba(139,92,246,0.35) 100%)",
                        }}
                      />
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Instrument Summary */}
            <div className="studio-card p-5">
              <h3 className="text-base font-semibold text-[#F8FAFC] mb-3">
                Instrument Summary
              </h3>
              <div className="space-y-2.5">
                {instruments.slice(0, 6).map((inst) => (
                  <div
                    key={inst.id}
                    className="flex items-center justify-between rounded-xl border border-[#252A3A] bg-[#10121A] px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-[#F8FAFC]">
                        {inst.name}
                      </p>
                      <p className="text-[11px] font-mono text-[#94A3B8]">
                        {inst.role.toUpperCase()} · {inst.presence_percentage}% active
                      </p>
                    </div>
                    <span className="ml-2 rounded-lg bg-[#8B5CF6]/15 px-2 py-0.5 text-xs font-mono text-[#8B5CF6]">
                      {Math.round(inst.confidence * 100)}%
                    </span>
                  </div>
                ))}
                {instruments.length === 0 && (
                  <p className="text-sm text-[#94A3B8]">
                    No distinct instrument layers crossed threshold.
                  </p>
                )}
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-[#252A3A] bg-[#10121A] p-4 flex items-start gap-3 text-xs text-[#94A3B8]">
            <Info className="h-4 w-4 text-[#06B6D4] mt-0.5 shrink-0" />
            <div className="space-y-1">
              <p className="text-[#F8FAFC] font-medium">Signal Engine Transparency</p>
              <p>{general.genre_note}</p>
              {report.analysis_engine_notes.map((n, idx) => (
                <p key={idx}>• {n}</p>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: INSTRUMENTS */}
      {activeTab === "instruments" && (
        <div className="space-y-4">
          <div className="rounded-xl border border-[#252A3A] bg-[#10121A] p-4 text-xs text-[#94A3B8]">
            {report.instrument_detection_note}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {instruments.map((inst) => (
              <div key={inst.id} className="studio-card p-5 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-[#8B5CF6]/20 px-2 py-0.5 text-[10px] font-mono uppercase text-[#8B5CF6]">
                        {inst.role}
                      </span>
                      <span className="text-xs font-mono text-[#94A3B8]">
                        {inst.frequency_band_hz}
                      </span>
                    </div>
                    <h3 className="mt-1.5 text-base font-bold text-[#F8FAFC]">
                      {inst.name}
                    </h3>
                    <p className="text-xs text-[#94A3B8]">{inst.family}</p>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold font-mono text-[#06B6D4]">
                      {Math.round(inst.confidence * 100)}%
                    </div>
                    <div className="text-[10px] font-mono text-[#94A3B8]">
                      EST. CONFIDENCE
                    </div>
                  </div>
                </div>

                {/* Confidence bar */}
                <div className="h-1.5 w-full rounded-full bg-[#252A3A] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4]"
                    style={{ width: `${Math.round(inst.confidence * 100)}%` }}
                  />
                </div>

                <p className="text-xs text-[#94A3B8] leading-relaxed">{inst.notes}</p>

                <div>
                  <p className="text-[11px] font-mono uppercase text-[#94A3B8] mb-2">
                    Active Time Intervals (Click to Seek)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {inst.intervals.map((iv, idx) => {
                      const isPlayingHere =
                        currentTime >= iv.start && currentTime <= iv.end;
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => jumpTo(iv.start)}
                          className={`rounded-lg border px-2.5 py-1 text-xs font-mono transition-colors ${
                            isPlayingHere
                              ? "border-[#06B6D4] bg-[#06B6D4]/20 text-[#F8FAFC]"
                              : "border-[#252A3A] bg-[#10121A] text-[#94A3B8] hover:border-[#8B5CF6] hover:text-[#F8FAFC]"
                          }`}
                        >
                          {formatTime(iv.start)}–{formatTime(iv.end)}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: MUSIC THEORY */}
      {activeTab === "theory" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#8B5CF6]/40 bg-[#8B5CF6]/10 p-4 text-xs text-[#F8FAFC]">
            <strong>Transcription Notice:</strong> {music_theory.transcription_disclaimer}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <MetricCard label="Key Signature" value={music_theory.key_signature} sub="Krumhansl-Schmuckler Profile" accent="#8B5CF6" />
            <MetricCard label="Scale Notes" value={music_theory.scale_notes.join(" · ")} sub={music_theory.scale_identification} accent="#06B6D4" />
            <MetricCard label="Harmonic Flow" value={music_theory.harmonic_progression_summary} sub="Primary Roman Numeral Cycle" accent="#22C55E" />
          </div>

          {/* Interactive Chord Progression Timeline */}
          <div className="studio-card p-5 space-y-4">
            <div>
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Estimated Chord Progression Timeline
              </h3>
              <p className="text-xs text-[#94A3B8]">
                Click any chord block to jump playback to that chord change
              </p>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 gap-2">
              {music_theory.chord_progression.map((ch, idx) => {
                const active = currentTime >= ch.start && currentTime <= ch.end;
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => jumpTo(ch.start)}
                    className={`rounded-xl border p-3 text-left transition-all ${
                      active
                        ? "border-[#06B6D4] bg-[#06B6D4]/20 shadow-lg shadow-[#06B6D4]/15"
                        : "border-[#252A3A] bg-[#10121A] hover:border-[#8B5CF6]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-base font-bold text-[#F8FAFC]">
                        {ch.chord}
                      </span>
                      <span className="text-[11px] font-mono text-[#8B5CF6]">
                        {ch.roman_numeral}
                      </span>
                    </div>
                    <div className="mt-1 text-[11px] font-mono text-[#94A3B8]">
                      {formatTime(ch.start)} · {Math.round(ch.confidence * 100)}%
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Melodic & Bassline Cards */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="studio-card p-5 space-y-3">
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Melodic Contour Estimate
              </h3>
              <div className="grid grid-cols-3 gap-2 text-xs font-mono">
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">LOW</div>
                  <div className="text-[#F8FAFC] font-bold">{music_theory.melodic_analysis.pitch_range_low}</div>
                </div>
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">MEDIAN</div>
                  <div className="text-[#06B6D4] font-bold">{music_theory.melodic_analysis.median_note}</div>
                </div>
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">HIGH</div>
                  <div className="text-[#F8FAFC] font-bold">{music_theory.melodic_analysis.pitch_range_high}</div>
                </div>
              </div>
              <p className="text-xs text-[#94A3B8]">
                {music_theory.melodic_analysis.contour_description} (
                {music_theory.melodic_analysis.melodic_density_notes_per_sec} notes/sec)
              </p>
              <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pt-1">
                {music_theory.melodic_analysis.estimated_notes.slice(0, 28).map((n, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => jumpTo(n.start)}
                    className="rounded-md border border-[#252A3A] bg-[#10121A] px-2 py-1 text-[11px] font-mono text-[#F8FAFC] hover:border-[#06B6D4]"
                  >
                    {n.note} <span className="text-[#94A3B8]">@{formatTime(n.start)}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="studio-card p-5 space-y-3">
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Bassline Estimate
              </h3>
              <div className="grid grid-cols-3 gap-2 text-xs font-mono">
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">DOM. ROOT</div>
                  <div className="text-[#22C55E] font-bold">{music_theory.bassline_analysis.dominant_root}</div>
                </div>
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">RANGE</div>
                  <div className="text-[#F8FAFC] font-bold">
                    {music_theory.bassline_analysis.lowest_note}–{music_theory.bassline_analysis.highest_note}
                  </div>
                </div>
                <div className="rounded-lg bg-[#10121A] border border-[#252A3A] p-2.5">
                  <div className="text-[#94A3B8]">SUB WEIGHT</div>
                  <div className="text-[#8B5CF6] font-bold">
                    {Math.round(music_theory.bassline_analysis.sub_bass_energy_ratio * 100)}%
                  </div>
                </div>
              </div>
              <p className="text-xs text-[#94A3B8]">
                {music_theory.bassline_analysis.movement_style}
              </p>
              <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pt-1">
                {music_theory.bassline_analysis.estimated_notes.slice(0, 28).map((n, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => jumpTo(n.start)}
                    className="rounded-md border border-[#252A3A] bg-[#10121A] px-2 py-1 text-[11px] font-mono text-[#F8FAFC] hover:border-[#22C55E]"
                  >
                    {n.note} <span className="text-[#94A3B8]">@{formatTime(n.start)}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: RHYTHM */}
      {activeTab === "rhythm" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <MetricCard label="Tempo" value={`${rhythm.bpm} BPM`} sub={`Stability ${Math.round(rhythm.tempo_stability * 100)}%`} accent="#8B5CF6" />
            <MetricCard label="Time Signature" value={rhythm.time_signature} sub="Estimated bar grouping" accent="#06B6D4" />
            <MetricCard label="Groove Feel" value={rhythm.groove_feel} sub={`Swing ratio ${rhythm.swing_ratio}`} accent="#22C55E" />
            <MetricCard label="Onset Density" value={`${rhythm.onset_density_per_sec}/s`} sub={`${rhythm.beat_count} tracked beats`} />
          </div>

          <div className="studio-card p-5 space-y-4">
            <div>
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Visual Beat & Downbeat Timeline
              </h3>
              <p className="text-xs text-[#94A3B8]">
                Cyan markers indicate estimated downbeats (bar 1). Click any beat to seek.
              </p>
            </div>
            <div className="relative h-20 rounded-xl border border-[#252A3A] bg-[#08090D] px-3 flex items-center overflow-hidden">
              {rhythm.beat_positions.slice(0, 180).map((bt, idx) => {
                const leftPct = (bt / Math.max(general.duration_seconds, 1)) * 100;
                const isDownbeat = rhythm.downbeats.includes(bt);
                const isActive = Math.abs(bt - currentTime) < 0.25;
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => jumpTo(bt)}
                    title={`Beat ${idx + 1} @ ${formatTime(bt)}`}
                    style={{ left: `${leftPct}%` }}
                    className={`absolute bottom-2 -translate-x-1/2 rounded-full transition-all ${
                      isActive
                        ? "w-1.5 h-14 bg-[#22C55E]"
                        : isDownbeat
                        ? "w-1 h-12 bg-[#06B6D4]"
                        : "w-0.5 h-6 bg-[#8B5CF6]/60 hover:bg-[#F8FAFC]"
                    }`}
                  />
                );
              })}
            </div>
            <p className="text-xs text-[#94A3B8]">{rhythm.time_signature_note}</p>
          </div>

          {rhythm.rhythmic_changes.length > 0 && (
            <div className="studio-card p-5">
              <h3 className="text-base font-semibold text-[#F8FAFC] mb-3">
                Detected Local Tempo Shifts
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {rhythm.rhythmic_changes.map((chg, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => jumpTo(chg.timestamp)}
                    className="rounded-xl border border-[#252A3A] bg-[#10121A] p-3 text-left hover:border-[#8B5CF6]"
                  >
                    <div className="text-xs font-mono text-[#06B6D4]">
                      @{formatTime(chg.timestamp)}
                    </div>
                    <div className="text-sm font-semibold text-[#F8FAFC]">
                      {chg.local_bpm} BPM ({chg.delta_bpm > 0 ? "+" : ""}{chg.delta_bpm})
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 5: SONG STRUCTURE */}
      {activeTab === "structure" && (
        <div className="space-y-6">
          <div className="studio-card p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-[#F8FAFC]">
                  Interactive Song Structure Timeline
                </h3>
                <p className="text-xs text-[#94A3B8]">
                  {structure.arrangement_summary} {structure.energy_arc}.
                </p>
              </div>
              <span className="text-xs font-mono text-[#06B6D4]">
                {structure.section_count} Sections
              </span>
            </div>

            <div className="flex h-16 w-full overflow-hidden rounded-xl border border-[#252A3A] bg-[#08090D]">
              {structure.sections.map((sec, idx) => {
                const widthPct = Math.max(
                  5,
                  (sec.duration / Math.max(general.duration_seconds, 1)) * 100
                );
                const color = SECTION_COLORS[idx % SECTION_COLORS.length];
                const isCurrent =
                  currentTime >= sec.start && currentTime <= sec.end;
                return (
                  <button
                    key={sec.id}
                    type="button"
                    onClick={() => jumpTo(sec.start)}
                    style={{
                      width: `${widthPct}%`,
                      backgroundColor: isCurrent ? `${color}55` : `${color}28`,
                      borderRight: "1px solid #08090D",
                    }}
                    className="h-full px-2 flex flex-col items-start justify-center text-left transition-colors hover:brightness-125 overflow-hidden"
                    title={`${sec.label}: ${formatTime(sec.start)} - ${formatTime(sec.end)}`}
                  >
                    <span className="truncate w-full text-xs font-semibold text-[#F8FAFC]">
                      {sec.label}
                    </span>
                    <span className="text-[10px] font-mono text-[#94A3B8]">
                      {formatTime(sec.start)}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {structure.sections.map((sec, idx) => {
              const color = SECTION_COLORS[idx % SECTION_COLORS.length];
              const isCurrent = currentTime >= sec.start && currentTime <= sec.end;
              return (
                <button
                  key={sec.id}
                  type="button"
                  onClick={() => jumpTo(sec.start)}
                  className={`studio-card p-4 text-left transition-all hover:border-[#8B5CF6] ${
                    isCurrent ? "border-[#06B6D4] bg-[#1B2030]" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="h-3 w-3 rounded-full"
                        style={{ backgroundColor: color }}
                      />
                      <span className="text-sm font-bold text-[#F8FAFC]">
                        {sec.label}
                      </span>
                    </div>
                    <span className="text-xs font-mono text-[#06B6D4]">
                      {formatTime(sec.start)} – {formatTime(sec.end)} ({sec.duration}s)
                    </span>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-[#94A3B8]">
                    <span>Energy: <strong className="text-[#F8FAFC]">{Math.round(sec.energy * 100)}%</strong></span>
                    <span>Delta: <strong className="text-[#F8FAFC]">{sec.energy_delta > 0 ? "+" : ""}{Math.round(sec.energy_delta * 100)}%</strong></span>
                    <span>Role: <strong className="text-[#F8FAFC]">{sec.dominant_role}</strong></span>
                  </div>
                  {sec.dominant_instruments.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {sec.dominant_instruments.map((instName) => (
                        <span
                          key={instName}
                          className="rounded-md border border-[#252A3A] bg-[#10121A] px-2 py-0.5 text-[11px] text-[#94A3B8]"
                        >
                          {instName}
                        </span>
                      ))}
                    </div>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 6: VOCALS */}
      {activeTab === "vocals" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              label="Vocal Presence"
              value={vocals.vocals_detected ? "Detected" : "Not Detected"}
              sub={`${Math.round(vocals.vocal_presence_ratio * 100)}% track activity`}
              accent={vocals.vocals_detected ? "#22C55E" : "#94A3B8"}
            />
            <MetricCard
              label="Approx. Register"
              value={vocals.approximate_register}
              sub={
                vocals.pitch_range_hz
                  ? `${vocals.pitch_range_hz[0]}–${vocals.pitch_range_hz[1]} Hz`
                  : "Pitch range unavailable"
              }
              accent="#06B6D4"
            />
            <MetricCard
              label="Whisper Lyrics"
              value={vocals.lyrics_available ? `${vocals.lyrics.length} Lines` : "Unavailable"}
              sub={vocals.lyrics_status}
              accent="#8B5CF6"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="studio-card p-5 space-y-4">
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Vocal Activity & Register Segments
              </h3>
              <p className="text-xs text-[#94A3B8]">{vocals.voice_presentation_note}</p>
              {vocals.segments.length > 0 ? (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {vocals.segments.map((seg, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => jumpTo(seg.start)}
                      className="w-full flex items-center justify-between rounded-xl border border-[#252A3A] bg-[#10121A] px-3.5 py-2.5 text-left hover:border-[#06B6D4]"
                    >
                      <div>
                        <span className="text-xs font-mono text-[#06B6D4]">
                          {formatTime(seg.start)} – {formatTime(seg.end)}
                        </span>
                        <div className="text-xs text-[#94A3B8]">
                          {seg.approximate_register}
                        </div>
                      </div>
                      <span className="text-xs font-mono text-[#F8FAFC]">
                        {seg.mean_pitch_hz ? `${seg.mean_pitch_hz} Hz` : "Unpitched"}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-[#252A3A] bg-[#10121A] p-4 text-sm text-[#94A3B8]">
                  No sustained lead vocal pitch segments were detected in this mix.
                </div>
              )}

              <div className="space-y-1.5 border-t border-[#252A3A] pt-3 text-xs text-[#94A3B8]">
                <p><strong className="text-[#F8FAFC]">Lead & Backing:</strong> {vocals.lead_and_backing_estimate}</p>
                <p><strong className="text-[#F8FAFC]">Harmonies:</strong> {vocals.harmony_estimate}</p>
                {vocals.vocal_effects_estimates.map((eff, i) => (
                  <p key={i}>• {eff}</p>
                ))}
              </div>
            </div>

            <div className="studio-card p-5 space-y-4">
              <h3 className="text-base font-semibold text-[#F8FAFC]">
                Whisper Lyrics Transcription
              </h3>
              {vocals.lyrics_available ? (
                <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                  {vocals.lyrics.map((line, idx) => {
                    const active = currentTime >= line.start && currentTime <= line.end;
                    return (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => jumpTo(line.start)}
                        className={`w-full rounded-xl border p-3 text-left transition-colors ${
                          active
                            ? "border-[#06B6D4] bg-[#06B6D4]/15"
                            : "border-[#252A3A] bg-[#10121A] hover:border-[#8B5CF6]"
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] font-mono text-[#06B6D4]">
                          <span>{formatTime(line.start)} → {formatTime(line.end)}</span>
                          <span className="text-[#94A3B8]">{Math.round(line.confidence * 100)}%</span>
                        </div>
                        <p className="mt-1 text-sm text-[#F8FAFC]">{line.text}</p>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="rounded-xl border border-[#252A3A] bg-[#10121A] p-5 text-sm text-[#94A3B8]">
                  <p className="font-medium text-[#F8FAFC] mb-1">No Lyrics Transcribed</p>
                  <p>{vocals.lyrics_status}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 7: PRODUCTION */}
      {activeTab === "production" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#252A3A] bg-[#10121A] p-4 text-xs text-[#94A3B8]">
            {production.disclaimer}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <MetricCard
              label="Stereo Width"
              value={`${production.stereo_width_label}`}
              sub={`Mid/Side Index: ${production.stereo_width_index}`}
              accent="#06B6D4"
            />
            <MetricCard
              label="L/R Panning Balance"
              value={production.panning_label}
              sub={`Balance score: ${production.panning_balance}`}
              accent="#8B5CF6"
            />
            <MetricCard
              label="Reverb Estimate"
              value={production.reverb_estimate.character}
              sub={`Est. RT60 ~${production.reverb_estimate.estimated_rt60_sec}s`}
              accent="#22C55E"
            />
            <MetricCard
              label="Compression / Dynamics"
              value={production.compression_estimate.character}
              sub={`Crest ${production.compression_estimate.crest_factor_db} dB · DR ${production.compression_estimate.dynamic_range_db} dB`}
            />
            <MetricCard
              label="Delay / Echo Cue"
              value={production.delay_estimate.detected ? `~${production.delay_estimate.estimated_delay_ms} ms` : "Subtle / None"}
              sub={production.delay_estimate.character}
            />
            <MetricCard
              label="Saturation & Layering"
              value={production.saturation_distortion_estimate.character}
              sub={`Layering density ${Math.round(production.layering_density_score * 100)}%`}
            />
          </div>

          {/* 7-Band EQ Spectrum */}
          <div className="studio-card p-5 space-y-4">
            <h3 className="text-base font-semibold text-[#F8FAFC]">
              7-Band Spectral EQ Balance (Relative dB & Energy Share)
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
              {production.eq_profile.map((band) => {
                const barHeight = Math.max(12, Math.min(100, band.relative_pct * 2.2));
                return (
                  <div
                    key={band.band}
                    className="rounded-xl border border-[#252A3A] bg-[#10121A] p-3 flex flex-col items-center"
                  >
                    <div className="h-28 w-full flex items-end justify-center bg-[#08090D] rounded-lg p-2 border border-[#252A3A]">
                      <div
                        className="w-7 rounded-t-md bg-gradient-to-t from-[#8B5CF6] to-[#06B6D4]"
                        style={{ height: `${barHeight}%` }}
                      />
                    </div>
                    <div className="mt-2.5 text-xs font-semibold text-[#F8FAFC]">
                      {band.band}
                    </div>
                    <div className="text-[10px] font-mono text-[#94A3B8]">
                      {band.range_hz}
                    </div>
                    <div className="mt-1 text-xs font-mono text-[#06B6D4]">
                      {band.energy_db} dB ({band.relative_pct}%)
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="border-t border-[#252A3A] pt-3 space-y-1 text-xs text-[#94A3B8]">
              <p className="text-[#F8FAFC] font-medium">{production.layering_summary}</p>
              {production.instrument_processing_notes.map((note, idx) => (
                <p key={idx}>• {note}</p>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 8: STEM SEPARATION */}
      {activeTab === "stems" && (
        <StemMixer
          analysisId={job.analysis_id}
          initialState={job.stem_state}
          demucsAvailable={capabilities?.demucs_available ?? true}
        />
      )}
    </div>
  );
}

function MetricCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: string;
  sub: string;
  accent?: string;
}) {
  return (
    <div className="studio-card p-4">
      <div className="text-[11px] font-mono uppercase tracking-wider text-[#94A3B8]">
        {label}
      </div>
      <div
        className="mt-1.5 text-lg font-bold truncate"
        style={{ color: accent || "#F8FAFC" }}
        title={value}
      >
        {value}
      </div>
      <div className="mt-1 text-xs text-[#94A3B8] truncate" title={sub}>
        {sub}
      </div>
    </div>
  );
}

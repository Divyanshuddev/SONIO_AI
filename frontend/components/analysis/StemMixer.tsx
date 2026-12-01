"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Download,
  Layers,
  Loader2,
  Pause,
  Play,
  Sparkles,
  Volume2,
  VolumeX,
} from "lucide-react";
import { api, resolveApiUrl } from "@/lib/api";
import { formatBytes, formatTime } from "@/lib/format";
import type { StemJobState } from "@/types/analysis";

interface StemMixerProps {
  analysisId: string;
  initialState?: StemJobState | null;
  demucsAvailable: boolean;
}

const STEM_COLORS: Record<string, string> = {
  vocals: "#06B6D4",
  drums: "#8B5CF6",
  bass: "#22C55E",
  guitar: "#F59E0B",
  piano: "#EC4899",
  other: "#94A3B8",
};

export function StemMixer({
  analysisId,
  initialState,
  demucsAvailable,
}: StemMixerProps) {
  const [stemState, setStemState] = useState<StemJobState>(
    initialState || {
      status: demucsAvailable ? "idle" : "unavailable",
      model_name: "htdemucs",
      progress: 0,
      message: demucsAvailable
        ? "Select a Demucs model and run neural stem separation."
        : "Demucs is not installed on the backend.",
      stems: [],
    }
  );
  const [selectedModel, setSelectedModel] = useState<"htdemucs" | "htdemucs_6s">("htdemucs");
  const [error, setError] = useState<string | null>(null);

  // Multitrack synchronized mixer state
  const audioRefs = useRef<Record<string, HTMLAudioElement | null>>({});
  const [volumes, setVolumes] = useState<Record<string, number>>({});
  const [muted, setMuted] = useState<Record<string, boolean>>({});
  const [soloStem, setSoloStem] = useState<string | null>(null);
  const [isPlayingAll, setIsPlayingAll] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);

  // Poll stem status while queued/processing with backoff on network errors
  useEffect(() => {
    if (stemState.status !== "queued" && stemState.status !== "processing") {
      return;
    }
    let active = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let failures = 0;

    const poll = async () => {
      if (!active) return;
      try {
        const latest = await api.getStems(analysisId);
        if (!active) return;
        failures = 0;
        setStemState(latest);
        if (latest.status === "queued" || latest.status === "processing") {
          timer = setTimeout(poll, 1800);
        }
      } catch {
        if (!active) return;
        failures += 1;
        const backoffMs = Math.min(15000, 2000 * Math.pow(2, Math.min(failures - 1, 3)));
        timer = setTimeout(poll, backoffMs);
      }
    };

    timer = setTimeout(poll, 1500);
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [analysisId, stemState.status]);

  // Apply mute/solo/volume across all stem audio elements
  useEffect(() => {
    for (const stem of stemState.stems) {
      const el = audioRefs.current[stem.id];
      if (!el) continue;
      const isMuted = Boolean(muted[stem.id]);
      const isSoloBlocked = soloStem !== null && soloStem !== stem.id;
      el.volume = isMuted || isSoloBlocked ? 0 : volumes[stem.id] ?? 0.9;
    }
  }, [volumes, muted, soloStem, stemState.stems]);

  const startSeparation = async () => {
    setError(null);
    setIsPlayingAll(false);
    try {
      const res = await api.startSeparation(analysisId, selectedModel);
      setStemState(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start Demucs stem separation."
      );
    }
  };

  const togglePlayAll = () => {
    const els = stemState.stems
      .map((s) => audioRefs.current[s.id])
      .filter((el): el is HTMLAudioElement => Boolean(el));
    if (els.length === 0) return;

    if (isPlayingAll) {
      els.forEach((el) => el.pause());
      setIsPlayingAll(false);
    } else {
      const targetTime = els[0].currentTime || 0;
      els.forEach((el) => {
        el.currentTime = targetTime;
        el.play().catch(() => {});
      });
      setIsPlayingAll(true);
    }
  };

  const seekAll = (targetSec: number) => {
    setCurrentTime(targetSec);
    stemState.stems.forEach((s) => {
      const el = audioRefs.current[s.id];
      if (el) el.currentTime = targetSec;
    });
  };

  const isRunning =
    stemState.status === "queued" || stemState.status === "processing";

  return (
    <div className="space-y-6">
      <div className="studio-card p-5 sm:p-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-[#06B6D4]">
              <Layers className="h-4 w-4" />
              Demucs Neural Stem Separation
            </div>
            <h3 className="mt-1 text-lg font-bold text-[#F8FAFC]">
              AI Multitrack Stem Isolator & Mixer
            </h3>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Generates real separated WAV stems on the Python backend using Meta
              Demucs. No synthetic or mock stem layers.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              value={selectedModel}
              onChange={(e) =>
                setSelectedModel(e.target.value as "htdemucs" | "htdemucs_6s")
              }
              disabled={isRunning || !demucsAvailable}
              className="rounded-xl border border-[#252A3A] bg-[#10121A] px-3.5 py-2.5 text-sm text-[#F8FAFC] focus:border-[#8B5CF6] focus:outline-none"
              aria-label="Demucs model selection"
            >
              <option value="htdemucs">htdemucs (4 stems: Vocals, Drums, Bass, Other)</option>
              <option value="htdemucs_6s">htdemucs_6s (6 stems: + Guitar, Piano)</option>
            </select>

            <button
              type="button"
              onClick={startSeparation}
              disabled={isRunning || !demucsAvailable}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-5 py-2.5 text-sm font-semibold text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/25 transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              {isRunning ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Separating ({stemState.progress}%)
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  {stemState.stems.length > 0 ? "Re-run Separation" : "Separate Stems"}
                </>
              )}
            </button>
          </div>
        </div>

        {(isRunning || stemState.status === "failed") && (
          <div className="mt-5 rounded-xl border border-[#252A3A] bg-[#10121A] p-4">
            <div className="flex items-center justify-between text-xs font-mono mb-2">
              <span className="text-[#F8FAFC]">{stemState.message}</span>
              <span className="text-[#06B6D4]">{stemState.progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-[#252A3A]">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  stemState.status === "failed"
                    ? "bg-[#EF4444]"
                    : "bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4]"
                }`}
                style={{ width: `${Math.max(4, stemState.progress)}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-sm text-[#EF4444]">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Multitrack Mixer Deck */}
      {stemState.stems.length > 0 && (
        <div className="studio-card p-5 sm:p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#252A3A] pb-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={togglePlayAll}
                className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#8B5CF6] text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/30 hover:opacity-90"
              >
                {isPlayingAll ? (
                  <Pause className="h-4 w-4" />
                ) : (
                  <Play className="h-4 w-4 ml-0.5" />
                )}
              </button>
              <div>
                <h4 className="text-sm font-semibold text-[#F8FAFC]">
                  Synchronized Stem Mixer ({stemState.model_name})
                </h4>
                <p className="text-xs font-mono text-[#94A3B8]">
                  {formatTime(currentTime)} / {formatTime(duration)}
                </p>
              </div>
            </div>

            <div className="flex-1 max-w-md flex items-center gap-3">
              <input
                type="range"
                min={0}
                max={Math.max(duration, 1)}
                step={0.1}
                value={currentTime}
                onChange={(e) => seekAll(parseFloat(e.target.value))}
                className="w-full"
                aria-label="Seek all stems"
              />
            </div>
          </div>

          <div className="space-y-3">
            {stemState.stems.map((stem, idx) => {
              const color = STEM_COLORS[stem.stem_name.toLowerCase()] || "#8B5CF6";
              const isMuted = Boolean(muted[stem.id]);
              const isSolo = soloStem === stem.id;
              const vol = volumes[stem.id] ?? 0.9;

              return (
                <div
                  key={stem.id}
                  className="rounded-xl border border-[#252A3A] bg-[#10121A] p-4 transition-colors hover:border-[#3b425c]"
                >
                  <audio
                    ref={(el) => {
                      audioRefs.current[stem.id] = el;
                    }}
                    src={resolveApiUrl(stem.stream_url)}
                    preload="metadata"
                    onLoadedMetadata={(e) => {
                      if (idx === 0 && e.currentTarget.duration > 0) {
                        setDuration(e.currentTarget.duration);
                      }
                    }}
                    onTimeUpdate={(e) => {
                      if (idx === 0) {
                        setCurrentTime(e.currentTarget.currentTime);
                      }
                    }}
                    onEnded={() => {
                      if (idx === 0) setIsPlayingAll(false);
                    }}
                  />

                  <div className="flex flex-col lg:flex-row lg:items-center gap-4">
                    <div className="w-40 shrink-0 flex items-center gap-2.5">
                      <span
                        className="h-3 w-3 rounded-full shrink-0"
                        style={{ backgroundColor: color }}
                      />
                      <div>
                        <div className="text-sm font-semibold capitalize text-[#F8FAFC]">
                          {stem.stem_name}
                        </div>
                        <div className="text-[11px] font-mono text-[#94A3B8]">
                          {formatBytes(stem.file_size_bytes)}
                        </div>
                      </div>
                    </div>

                    {/* Stem Waveform */}
                    <div
                      onClick={(e) => {
                        const rect = e.currentTarget.getBoundingClientRect();
                        const ratio = Math.max(
                          0,
                          Math.min(1, (e.clientX - rect.left) / rect.width)
                        );
                        if (duration > 0) seekAll(ratio * duration);
                      }}
                      className="flex-1 h-12 cursor-pointer rounded-lg border border-[#252A3A] bg-[#08090D] px-2 flex items-center gap-[2px]"
                    >
                      {stem.waveform_peaks.map((pk, i) => {
                        const pct = idx === 0 && duration > 0 ? currentTime / duration : currentTime / Math.max(duration, 1);
                        const active = i / stem.waveform_peaks.length <= pct;
                        return (
                          <div
                            key={i}
                            className="flex-1 rounded-full"
                            style={{
                              height: `${Math.max(10, pk * 88)}%`,
                              backgroundColor: active ? color : "#252A3A",
                            }}
                          />
                        );
                      })}
                    </div>

                    {/* Mixer Controls: Mute / Solo / Fader / Download */}
                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() =>
                          setMuted((m) => ({ ...m, [stem.id]: !m[stem.id] }))
                        }
                        className={`rounded-lg border px-2.5 py-1.5 text-xs font-mono font-semibold transition-colors ${
                          isMuted
                            ? "border-[#EF4444]/60 bg-[#EF4444]/20 text-[#EF4444]"
                            : "border-[#252A3A] bg-[#151824] text-[#94A3B8] hover:text-[#F8FAFC]"
                        }`}
                        title="Mute stem"
                      >
                        M
                      </button>

                      <button
                        type="button"
                        onClick={() =>
                          setSoloStem((prev) => (prev === stem.id ? null : stem.id))
                        }
                        className={`rounded-lg border px-2.5 py-1.5 text-xs font-mono font-semibold transition-colors ${
                          isSolo
                            ? "border-[#06B6D4] bg-[#06B6D4]/20 text-[#06B6D4]"
                            : "border-[#252A3A] bg-[#151824] text-[#94A3B8] hover:text-[#F8FAFC]"
                        }`}
                        title="Solo stem"
                      >
                        S
                      </button>

                      <div className="flex items-center gap-1.5 rounded-lg border border-[#252A3A] bg-[#151824] px-2.5 py-1.5">
                        {isMuted || vol === 0 ? (
                          <VolumeX className="h-3.5 w-3.5 text-[#EF4444]" />
                        ) : (
                          <Volume2 className="h-3.5 w-3.5 text-[#94A3B8]" />
                        )}
                        <input
                          type="range"
                          min={0}
                          max={1}
                          step={0.02}
                          value={vol}
                          onChange={(e) =>
                            setVolumes((v) => ({
                              ...v,
                              [stem.id]: parseFloat(e.target.value),
                            }))
                          }
                          className="w-20"
                          aria-label={`${stem.stem_name} volume`}
                        />
                      </div>

                      <a
                        href={resolveApiUrl(stem.download_url)}
                        download
                        className="inline-flex items-center gap-1.5 rounded-lg border border-[#252A3A] bg-[#151824] px-3 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-[#8B5CF6]"
                      >
                        <Download className="h-3.5 w-3.5 text-[#06B6D4]" />
                        WAV
                      </a>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

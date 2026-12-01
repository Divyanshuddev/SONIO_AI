"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Pause,
  Play,
  Repeat,
  RotateCcw,
  RotateCw,
  Volume2,
  VolumeX,
} from "lucide-react";
import { formatTime } from "@/lib/format";
import { resolveApiUrl } from "@/lib/api";

interface AudioPlayerProps {
  src: string;
  title: string;
  waveformPeaks?: number[];
  durationHint?: number;
  currentTime: number;
  onTimeUpdate: (time: number) => void;
  seekTrigger?: { time: number; seq: number } | null;
}

const SPEEDS = [0.75, 1, 1.25, 1.5];

export function AudioPlayer({
  src,
  title,
  waveformPeaks = [],
  durationHint = 0,
  currentTime,
  onTimeUpdate,
  seekTrigger,
}: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const waveRef = useRef<HTMLDivElement | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [measuredDuration, setMeasuredDuration] = useState(0);
  const duration = measuredDuration > 0 ? measuredDuration : durationHint;
  const setDuration = setMeasuredDuration;
  const [volume, setVolume] = useState(0.9);
  const [muted, setMuted] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [loopEnabled, setLoopEnabled] = useState(false);
  const [loopStart, setLoopStart] = useState<number | null>(null);
  const [loopEnd, setLoopEnd] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const resolvedSrc = useMemo(() => resolveApiUrl(src), [src]);

  const seekTo = useCallback(
    (targetTime: number, autoPlay = false) => {
      const audio = audioRef.current;
      if (!audio) return;
      const maxD = audio.duration || duration || durationHint || 0;
      const clamped = Math.max(0, Math.min(targetTime, maxD > 0 ? maxD : targetTime));
      audio.currentTime = clamped;
      onTimeUpdate(clamped);
      if (autoPlay) {
        audio.play().catch(() => {});
      }
    },
    [duration, durationHint, onTimeUpdate]
  );

  useEffect(() => {
    if (seekTrigger) {
      seekTo(seekTrigger.time, true);
    }
  }, [seekTrigger, seekTo]);

  const togglePlay = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) {
      audio.play().catch((err) => {
        setErrorMsg(err?.message || "Playback blocked by browser");
      });
    } else {
      audio.pause();
    }
  }, []);

  // Keyboard shortcuts (ignored when typing in inputs)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if (e.code === "Space") {
        e.preventDefault();
        togglePlay();
      } else if (e.code === "ArrowLeft") {
        e.preventDefault();
        seekTo((audioRef.current?.currentTime || 0) - 5);
      } else if (e.code === "ArrowRight") {
        e.preventDefault();
        seekTo((audioRef.current?.currentTime || 0) + 5);
      } else if (e.key.toLowerCase() === "m") {
        setMuted((m) => !m);
      } else if (e.key.toLowerCase() === "l") {
        setLoopEnabled((l) => !l);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [seekTo, togglePlay]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.volume = muted ? 0 : volume;
  }, [volume, muted]);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.playbackRate = speed;
  }, [speed]);

  const handleTimeUpdateInternal = () => {
    const audio = audioRef.current;
    if (!audio) return;
    const t = audio.currentTime;
    if (
      loopEnabled &&
      loopStart !== null &&
      loopEnd !== null &&
      loopEnd > loopStart + 0.3 &&
      t >= loopEnd
    ) {
      audio.currentTime = loopStart;
      onTimeUpdate(loopStart);
      return;
    }
    onTimeUpdate(t);
  };

  const handleWaveformClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = waveRef.current?.getBoundingClientRect();
    if (!rect || duration <= 0) return;
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    seekTo(ratio * duration);
  };

  const setLoopPointA = () => {
    setLoopStart(currentTime);
    if (loopEnd !== null && loopEnd <= currentTime) setLoopEnd(null);
    setLoopEnabled(true);
  };

  const setLoopPointB = () => {
    const start = loopStart ?? 0;
    if (currentTime > start + 0.4) {
      setLoopStart(start);
      setLoopEnd(currentTime);
      setLoopEnabled(true);
    }
  };

  const clearLoop = () => {
    setLoopEnabled(false);
    setLoopStart(null);
    setLoopEnd(null);
  };

  const bars =
    waveformPeaks.length > 0
      ? waveformPeaks
      : Array.from({ length: 120 }, (_, i) => 0.25 + 0.55 * Math.abs(Math.sin(i * 0.23)));

  const progressRatio = duration > 0 ? Math.min(1, currentTime / duration) : 0;
  const loopStartRatio =
    loopStart !== null && duration > 0 ? Math.max(0, Math.min(1, loopStart / duration)) : null;
  const loopEndRatio =
    loopEnd !== null && duration > 0 ? Math.max(0, Math.min(1, loopEnd / duration)) : null;

  return (
    <div className="studio-card p-4 sm:p-5 glow-purple">
      <audio
        ref={audioRef}
        src={resolvedSrc}
        loop={loopEnabled && loopStart === null && loopEnd === null}
        onPlay={() => {
          setIsPlaying(true);
          setErrorMsg(null);
        }}
        onPause={() => setIsPlaying(false)}
        onEnded={() => setIsPlaying(false)}
        onLoadedMetadata={(e) => {
          const d = e.currentTarget.duration;
          if (Number.isFinite(d) && d > 0) setDuration(d);
        }}
        onTimeUpdate={handleTimeUpdateInternal}
        onError={() =>
          setErrorMsg("Unable to stream audio source from backend.")
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-3">
        <div className="min-w-0">
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#06B6D4]">
            Master Transport Deck
          </p>
          <h3 className="truncate text-sm sm:text-base font-semibold text-[#F8FAFC]">
            {title}
          </h3>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
          <span className="rounded-lg border border-[#252A3A] bg-[#10121A] px-2.5 py-1 text-[#F8FAFC]">
            {formatTime(currentTime)} <span className="text-[#94A3B8]">/ {formatTime(duration)}</span>
          </span>
          <span className="hidden lg:inline text-[11px] text-[#94A3B8]">
            Space: Play · ←/→: ±5s · L: Loop · M: Mute
          </span>
        </div>
      </div>

      {/* Interactive Waveform Scrubbing Bar */}
      <div
        ref={waveRef}
        onClick={handleWaveformClick}
        role="slider"
        aria-label="Audio waveform seek bar"
        aria-valuemin={0}
        aria-valuemax={Math.round(duration)}
        aria-valuenow={Math.round(currentTime)}
        tabIndex={0}
        className="relative h-16 sm:h-20 w-full cursor-pointer select-none overflow-hidden rounded-xl border border-[#252A3A] bg-[#08090D] px-2 flex items-center gap-[2px]"
      >
        {loopStartRatio !== null && loopEndRatio !== null && (
          <div
            className="pointer-events-none absolute inset-y-0 bg-[#06B6D4]/15 border-x border-[#06B6D4]/70"
            style={{
              left: `${loopStartRatio * 100}%`,
              width: `${Math.max(0.5, (loopEndRatio - loopStartRatio) * 100)}%`,
            }}
          />
        )}

        {bars.map((peak, idx) => {
          const barPos = idx / bars.length;
          const played = barPos <= progressRatio;
          const heightPct = Math.max(12, Math.min(96, peak * 92));
          return (
            <div
              key={idx}
              className="flex-1 rounded-full transition-colors duration-75"
              style={{
                height: `${heightPct}%`,
                background: played
                  ? "linear-gradient(180deg, #06B6D4 0%, #8B5CF6 100%)"
                  : "#252A3A",
              }}
            />
          );
        })}

        <div
          className="pointer-events-none absolute inset-y-0 w-0.5 bg-[#F8FAFC] shadow-[0_0_8px_#06B6D4]"
          style={{ left: `${progressRatio * 100}%` }}
        />
      </div>

      {errorMsg && (
        <p className="mt-2 text-xs text-[#EF4444]">{errorMsg}</p>
      )}

      {/* Controls */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => seekTo(currentTime - 5)}
            className="rounded-xl border border-[#252A3A] bg-[#10121A] p-2 text-[#94A3B8] hover:border-[#8B5CF6]/50 hover:text-[#F8FAFC]"
            title="Rewind 5s"
          >
            <RotateCcw className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={togglePlay}
            className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#06B6D4] text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/30 hover:opacity-90"
            aria-label={isPlaying ? "Pause" : "Play"}
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 ml-0.5" />}
          </button>

          <button
            type="button"
            onClick={() => seekTo(currentTime + 5)}
            className="rounded-xl border border-[#252A3A] bg-[#10121A] p-2 text-[#94A3B8] hover:border-[#8B5CF6]/50 hover:text-[#F8FAFC]"
            title="Forward 5s"
          >
            <RotateCw className="h-4 w-4" />
          </button>

          {/* Loop selection */}
          <div className="ml-1 flex items-center gap-1 rounded-xl border border-[#252A3A] bg-[#10121A] p-1 text-xs">
            <button
              type="button"
              onClick={() => setLoopEnabled((v) => !v)}
              className={`rounded-lg px-2 py-1 flex items-center gap-1 transition-colors ${
                loopEnabled ? "bg-[#06B6D4]/20 text-[#06B6D4]" : "text-[#94A3B8] hover:text-[#F8FAFC]"
              }`}
              title="Toggle Loop (L)"
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={setLoopPointA}
              className="rounded-lg px-2 py-1 font-mono text-[#94A3B8] hover:bg-[#1B2030] hover:text-[#F8FAFC]"
              title="Set Loop Start (A)"
            >
              A{loopStart !== null ? `:${formatTime(loopStart)}` : ""}
            </button>
            <button
              type="button"
              onClick={setLoopPointB}
              className="rounded-lg px-2 py-1 font-mono text-[#94A3B8] hover:bg-[#1B2030] hover:text-[#F8FAFC]"
              title="Set Loop End (B)"
            >
              B{loopEnd !== null ? `:${formatTime(loopEnd)}` : ""}
            </button>
            {(loopStart !== null || loopEnd !== null) && (
              <button
                type="button"
                onClick={clearLoop}
                className="rounded-lg px-1.5 py-1 text-[#EF4444] hover:bg-[#EF4444]/10"
                title="Clear Loop"
              >
                ×
              </button>
            )}
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Speed selector */}
          <div className="flex items-center gap-1 rounded-xl border border-[#252A3A] bg-[#10121A] p-1">
            {SPEEDS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSpeed(s)}
                className={`rounded-lg px-2 py-1 text-xs font-mono transition-colors ${
                  speed === s
                    ? "bg-[#8B5CF6] text-[#F8FAFC]"
                    : "text-[#94A3B8] hover:text-[#F8FAFC]"
                }`}
              >
                {s}x
              </button>
            ))}
          </div>

          {/* Volume */}
          <div className="flex items-center gap-2 rounded-xl border border-[#252A3A] bg-[#10121A] px-2.5 py-1.5">
            <button
              type="button"
              onClick={() => setMuted((m) => !m)}
              className="text-[#94A3B8] hover:text-[#F8FAFC]"
              aria-label={muted ? "Unmute" : "Mute"}
            >
              {muted || volume === 0 ? (
                <VolumeX className="h-4 w-4 text-[#EF4444]" />
              ) : (
                <Volume2 className="h-4 w-4 text-[#06B6D4]" />
              )}
            </button>
            <input
              type="range"
              min={0}
              max={1}
              step={0.02}
              value={muted ? 0 : volume}
              onChange={(e) => {
                setMuted(false);
                setVolume(parseFloat(e.target.value));
              }}
              className="w-20"
              aria-label="Master volume"
            />
          </div>
        </div>
      </div>
    </div>
  );
}

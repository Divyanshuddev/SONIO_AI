"use client";

import React, { useEffect, useRef } from "react";

export function HeroWaveform() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let phase = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    window.addEventListener("resize", resize);

    const draw = () => {
      const rect = canvas.getBoundingClientRect();
      const w = rect.width;
      const h = rect.height;
      ctx.clearRect(0, 0, w, h);

      const barCount = Math.max(48, Math.floor(w / 10));
      const barWidth = Math.max(3, (w / barCount) * 0.56);
      const gap = w / barCount;
      const midY = h / 2;

      for (let i = 0; i < barCount; i++) {
        const norm = i / barCount;
        const envelope = Math.sin(norm * Math.PI);
        const wave1 = Math.sin(norm * 14 + phase);
        const wave2 = Math.cos(norm * 23 - phase * 1.35);
        const wave3 = Math.sin(norm * 7 + phase * 0.65);
        const amp = (0.22 + 0.78 * Math.abs(wave1 * 0.45 + wave2 * 0.35 + wave3 * 0.2)) * envelope;
        const barH = Math.max(6, amp * (h * 0.82));

        const grad = ctx.createLinearGradient(0, midY - barH / 2, 0, midY + barH / 2);
        grad.addColorStop(0, "rgba(6, 182, 212, 0.92)");
        grad.addColorStop(0.5, "rgba(139, 92, 246, 0.95)");
        grad.addColorStop(1, "rgba(6, 182, 212, 0.75)");

        ctx.fillStyle = grad;
        const x = i * gap + (gap - barWidth) / 2;
        const y = midY - barH / 2;
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barH, barWidth / 2);
        ctx.fill();
      }

      phase += 0.028;
      rafId = requestAnimationFrame(draw);
    };

    rafId = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <div className="relative w-full overflow-hidden rounded-2xl border border-[#252A3A] bg-[#10121A]/90 p-4 sm:p-6 studio-grid-bg glow-purple">
      <div className="mb-3 flex items-center justify-between text-xs font-mono text-[#94A3B8]">
        <span className="inline-flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-[#22C55E] animate-pulse" />
          SONIQ SPECTRAL ENGINE // 22.05–44.1 kHz
        </span>
        <span className="hidden sm:inline text-[#06B6D4]">
          CHROMA · HPSS · DEMUCS · WHISPER
        </span>
      </div>
      <canvas
        ref={canvasRef}
        className="h-36 sm:h-48 w-full block"
        aria-label="Animated SONIQ AI audio waveform"
      />
    </div>
  );
}

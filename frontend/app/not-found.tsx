"use client";

import Link from "next/link";
import { AudioWaveform, ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-[#08090D] text-[#F8FAFC] px-4">
      <div className="flex flex-col items-center text-center space-y-6 max-w-lg">
        {/* Logo mark */}
        <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#06B6D4] shadow-lg shadow-[#8B5CF6]/20">
          <AudioWaveform className="h-8 w-8 text-white" />
        </div>

        {/* 404 */}
        <div className="space-y-1">
          <p className="text-sm font-mono text-[#8B5CF6] uppercase tracking-widest">
            404
          </p>
          <h1 className="text-4xl font-bold text-[#F8FAFC]">
            Track Not Found
          </h1>
          <p className="text-[#94A3B8] mt-2 text-sm">
            The page you&apos;re looking for doesn&apos;t exist or has been
            moved.
          </p>
        </div>

        {/* Decorative waveform */}
        <div className="flex items-end gap-0.5 h-10 opacity-30">
          {[3, 7, 5, 10, 4, 8, 6, 2, 9, 5, 7, 3, 6, 10, 4, 8, 3].map(
            (h, i) => (
              <div
                key={i}
                className="w-1 rounded-full bg-[#8B5CF6]"
                style={{ height: `${h * 4}px` }}
              />
            )
          )}
        </div>

        {/* Action */}
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-lg bg-[#8B5CF6] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#7C3AED] transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to SONIQ AI
        </Link>
      </div>
    </div>
  );
}

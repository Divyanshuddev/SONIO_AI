"use client";

import React from "react";
import { motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Circle, Loader2, RefreshCw } from "lucide-react";
import type { AnalysisJob } from "@/types/analysis";

interface ProcessingTimelineProps {
  job: AnalysisJob;
  onRetry?: () => void;
}

export function ProcessingTimeline({ job, onRetry }: ProcessingTimelineProps) {
  return (
    <div className="studio-card p-6 sm:p-8 glow-purple">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full border border-[#8B5CF6]/40 bg-[#8B5CF6]/15 px-3 py-1 text-xs font-mono text-[#8B5CF6]">
            {job.status === "failed" ? (
              <AlertCircle className="h-3.5 w-3.5 text-[#EF4444]" />
            ) : (
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#06B6D4]" />
            )}
            {job.status === "failed" ? "PIPELINE ERROR" : "LIVE SIGNAL PROCESSING"}
          </span>
          <h2 className="mt-3 text-xl sm:text-2xl font-bold text-[#F8FAFC]">
            Analyzing {job.filename}
          </h2>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Running real Librosa, SciPy, and Whisper MIR stages on background workers.
          </p>
        </div>

        <div className="text-left sm:text-right">
          <div className="text-3xl font-bold font-mono text-[#06B6D4]">
            {job.progress}%
          </div>
          <div className="text-xs font-mono uppercase tracking-wider text-[#94A3B8]">
            Stage: {job.current_stage.replace(/_/g, " ")}
          </div>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="mb-8 h-3 w-full overflow-hidden rounded-full border border-[#252A3A] bg-[#08090D]">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-[#8B5CF6] via-[#06B6D4] to-[#22C55E]"
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(4, job.progress)}%` }}
          transition={{ duration: 0.35 }}
        />
      </div>

      {/* Stage List */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {job.stage_details.map((stage, idx) => {
          const isRunning = stage.status === "in_progress";
          const isDone = stage.status === "completed";
          const isFailed = stage.status === "failed";

          return (
            <div
              key={stage.stage}
              className={`rounded-xl border p-4 transition-all ${
                isRunning
                  ? "border-[#06B6D4]/70 bg-[#1B2030] shadow-lg shadow-[#06B6D4]/10"
                  : isDone
                  ? "border-[#22C55E]/40 bg-[#10121A]"
                  : isFailed
                  ? "border-[#EF4444]/60 bg-[#EF4444]/10"
                  : "border-[#252A3A] bg-[#10121A]/70 opacity-75"
              }`}
            >
              <div className="flex items-start gap-3">
                <div className="mt-0.5 shrink-0">
                  {isDone ? (
                    <CheckCircle2 className="h-5 w-5 text-[#22C55E]" />
                  ) : isRunning ? (
                    <Loader2 className="h-5 w-5 animate-spin text-[#06B6D4]" />
                  ) : isFailed ? (
                    <AlertCircle className="h-5 w-5 text-[#EF4444]" />
                  ) : (
                    <Circle className="h-5 w-5 text-[#252A3A]" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#F8FAFC]">
                      {idx + 1}. {stage.label}
                    </span>
                    <span className="text-[10px] font-mono uppercase text-[#94A3B8]">
                      {stage.status.replace("_", " ")}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[#94A3B8] leading-relaxed">
                    {stage.message}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {job.status === "failed" && (
        <div className="mt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-[#EF4444]/50 bg-[#EF4444]/10 p-4">
          <div className="text-sm text-[#EF4444]">
            <strong>Analysis failed:</strong> {job.error_message || "Unknown processing error."}
          </div>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center gap-2 rounded-xl border border-[#EF4444]/50 bg-[#151824] px-4 py-2 text-sm font-medium text-[#F8FAFC] hover:bg-[#1B2030]"
            >
              <RefreshCw className="h-4 w-4" />
              Re-check Status
            </button>
          )}
        </div>
      )}
    </div>
  );
}

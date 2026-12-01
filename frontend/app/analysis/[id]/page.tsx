"use client";
import React, { useCallback, useEffect, useState, Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, ArrowLeft, Loader2 } from "lucide-react";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { ProcessingTimeline } from "@/components/analysis/ProcessingTimeline";
import { AnalysisDashboard } from "@/components/analysis/AnalysisDashboard";
import { addLocalAnalysisId, api } from "@/lib/api";
import type { AnalysisJob } from "@/types/analysis";

function AnalysisDetailContent() {
  const params = useParams<{ id: string }>();
  const analysisId = params?.id || "";

  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadJob = useCallback(async () => {
    if (!analysisId) return;
    try {
      const data = await api.getAnalysis(analysisId);
      setJob(data);
      addLocalAnalysisId(data.analysis_id);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load analysis job."
      );
    } finally {
      setLoading(false);
    }
  }, [analysisId]);

  useEffect(() => {
    let active = true;
    async function init() {
      if (!analysisId) return;
      try {
        const data = await api.getAnalysis(analysisId);
        if (!active) return;
        setJob(data);
        addLocalAnalysisId(data.analysis_id);
        setError(null);
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load analysis job."
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [analysisId]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "processing")) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const st = await api.getAnalysisStatus(analysisId);
        if (st.status === "completed") {
          const full = await api.getAnalysis(analysisId);
          setJob(full);
        } else {
          setJob((prev) =>
            prev
              ? {
                  ...prev,
                  status: st.status,
                  current_stage: st.current_stage,
                  progress: st.progress,
                  stage_details: st.stage_details,
                  error_message: st.error_message,
                  updated_at: st.updated_at,
                  completed_at: st.completed_at,
                }
              : prev
          );
        }
      } catch {
        // retry on next tick
      }
    }, 900);

    return () => clearInterval(timer);
  }, [analysisId, job]);

  return (
    <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href="/analyze"
          className="inline-flex items-center gap-2 text-sm text-[#94A3B8] hover:text-[#F8FAFC]"
        >
          <ArrowLeft className="h-4 w-4" />
          Analyze Another Song
        </Link>
      </div>

      {loading && (
        <div className="studio-card p-12 flex flex-col items-center justify-center text-center">
          <Loader2 className="h-8 w-8 animate-spin text-[#06B6D4]" />
          <p className="mt-3 text-sm text-[#94A3B8]">
            Connecting to SONIQ AI analysis worker...
          </p>
        </div>
      )}

      {!loading && error && (
        <div className="studio-card p-6 border-[#EF4444]/40 bg-[#EF4444]/10 flex items-start gap-3 text-sm text-[#EF4444]">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Unable to load analysis</p>
            <p className="mt-1">{error}</p>
          </div>
        </div>
      )}

      {!loading && job && job.status !== "completed" && (
        <ProcessingTimeline job={job} onRetry={loadJob} />
      )}

      {!loading && job && job.status === "completed" && job.report && (
        <AnalysisDashboard job={job} />
      )}
    </main>
  );
}

function FallbackLoader() {
  return (
    <main className="flex-1 flex items-center justify-center min-h-[60vh]">
      <Loader2 className="h-8 w-8 animate-spin text-[#06B6D4]" />
    </main>
  );
}

export default function AnalysisDetailPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#08090D] text-[#F8FAFC]">
      <Navbar />
      <Suspense fallback={<FallbackLoader />}>
        <AnalysisDetailContent />
      </Suspense>
      <Footer />
    </div>
  );
}

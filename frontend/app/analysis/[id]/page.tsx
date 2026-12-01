"use client";
import React, { useCallback, useEffect, useState, Suspense } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, ArrowLeft, Loader2, RefreshCw, WifiOff } from "lucide-react";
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
  const [networkWarning, setNetworkWarning] = useState<string | null>(null);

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

  const jobStatus = job?.status;

  useEffect(() => {
    if (jobStatus !== "queued" && jobStatus !== "processing") {
      return;
    }
    let active = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let failures = 0;

    const poll = async () => {
      if (!active) return;
      try {
        const st = await api.getAnalysisStatus(analysisId);
        if (!active) return;
        failures = 0;
        setNetworkWarning(null);

        if (st.status === "completed") {
          const full = await api.getAnalysis(analysisId);
          if (active) setJob(full);
          return;
        }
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
        if (st.status === "failed") return;
        timer = setTimeout(poll, 1200);
      } catch {
        if (!active) return;
        failures += 1;
        if (failures >= 2) {
          setNetworkWarning(
            "Connection interrupted (Wi-Fi, VPN, or browser TLS verifier changed). Retrying automatically — if it persists, refresh or restart your browser."
          );
        }
        const backoffMs = Math.min(15000, 1500 * Math.pow(2, Math.min(failures - 1, 3)));
        timer = setTimeout(poll, backoffMs);
      }
    };

    timer = setTimeout(poll, 1000);
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [analysisId, jobStatus]);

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

      {!loading && networkWarning && (
        <div className="studio-card p-4 border-[#F59E0B]/40 bg-[#F59E0B]/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm text-[#FBBF24]">
          <div className="flex items-start gap-2.5">
            <WifiOff className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{networkWarning}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadJob()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#F59E0B]/40 bg-[#10121A] px-3 py-1.5 text-xs font-medium text-[#F8FAFC] hover:border-[#F59E0B] shrink-0"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry Now
          </button>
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

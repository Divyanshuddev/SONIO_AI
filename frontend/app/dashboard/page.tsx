"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Archive,
  AudioWaveform,
  ExternalLink,
  FileJson,
  FileText,
  Loader2,
  Plus,
  Trash2,
} from "lucide-react";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { api, getLocalAnalysisIds, removeLocalAnalysisId } from "@/lib/api";
import { formatDate, formatTime } from "@/lib/format";
import type { HistoryItem } from "@/types/analysis";

export default function DashboardPage() {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function fetchHistory() {
      const ids = getLocalAnalysisIds();
      if (ids.length === 0) {
        if (active) {
          setItems([]);
          setLoading(false);
        }
        return;
      }
      try {
        const res = await api.getHistory(ids);
        if (active) {
          setItems(res.items);
          setError(null);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to load recent analyses."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void fetchHistory();
    return () => {
      active = false;
    };
  }, []);

  const handleDelete = async (analysisId: string) => {
    setBusyId(analysisId);
    try {
      await api.deleteAnalysis(analysisId).catch(() => {});
      removeLocalAnalysisId(analysisId);
      setItems((prev) => prev.filter((item) => item.analysis_id !== analysisId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#08090D] text-[#F8FAFC]">
      <Navbar />
      <main className="flex-1 mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <p className="text-xs font-mono uppercase tracking-widest text-[#06B6D4]">
              Open Source Studio Library
            </p>
            <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[#F8FAFC]">
              Recent Analyzed Tracks
            </h1>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Stored in this browser session — no login required. Open any track
              to inspect timelines or download PDF, JSON, CSV, and ZIP bundles.
            </p>
          </div>
          <Link
            href="/analyze"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-5 py-2.5 text-sm font-semibold text-[#F8FAFC]"
          >
            <Plus className="h-4 w-4" />
            New Analysis
          </Link>
        </div>

        {error && (
          <div className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-4 text-sm text-[#EF4444]">
            {error}
          </div>
        )}

        {loading ? (
          <div className="studio-card p-12 flex justify-center">
            <Loader2 className="h-7 w-7 animate-spin text-[#06B6D4]" />
          </div>
        ) : items.length === 0 ? (
          <div className="studio-card p-12 text-center space-y-4">
            <AudioWaveform className="h-10 w-10 text-[#8B5CF6] mx-auto" />
            <h3 className="text-lg font-semibold text-[#F8FAFC]">
              No analyzed songs in this browser yet
            </h3>
            <p className="text-sm text-[#94A3B8]">
              Upload a track in the Analyze Studio to inspect chords,
              instruments, rhythm, stems, and download your full report.
            </p>
            <Link
              href="/analyze"
              className="inline-flex items-center gap-2 rounded-xl border border-[#252A3A] bg-[#10121A] px-5 py-2.5 text-sm font-semibold text-[#F8FAFC] hover:border-[#8B5CF6]"
            >
              Analyze Your First Song
            </Link>
          </div>
        ) : (
          <div className="studio-card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#252A3A] bg-[#10121A] text-xs font-mono uppercase text-[#94A3B8]">
                  <tr>
                    <th className="px-5 py-3.5">Track</th>
                    <th className="px-5 py-3.5">Duration</th>
                    <th className="px-5 py-3.5">BPM / Key</th>
                    <th className="px-5 py-3.5">Status</th>
                    <th className="px-5 py-3.5">Date</th>
                    <th className="px-5 py-3.5 text-right">Actions & Downloads</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#252A3A]">
                  {items.map((item) => (
                    <tr
                      key={item.analysis_id}
                      className="hover:bg-[#1B2030]/60 transition-colors"
                    >
                      <td className="px-5 py-4 font-medium text-[#F8FAFC]">
                        <Link
                          href={`/analysis/${item.analysis_id}`}
                          className="hover:text-[#06B6D4]"
                        >
                          {item.filename}
                        </Link>
                      </td>
                      <td className="px-5 py-4 font-mono text-xs text-[#94A3B8]">
                        {formatTime(item.duration_seconds)}
                      </td>
                      <td className="px-5 py-4 font-mono text-xs text-[#F8FAFC]">
                        {item.tempo_bpm ? `${item.tempo_bpm} BPM` : "—"}{" "}
                        {item.musical_key ? `· ${item.musical_key}` : ""}
                      </td>
                      <td className="px-5 py-4">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-mono ${
                            item.status === "completed"
                              ? "bg-[#22C55E]/15 text-[#22C55E]"
                              : item.status === "failed"
                              ? "bg-[#EF4444]/15 text-[#EF4444]"
                              : "bg-[#06B6D4]/15 text-[#06B6D4]"
                          }`}
                        >
                          {item.status}
                        </span>
                      </td>
                      <td className="px-5 py-4 text-xs text-[#94A3B8]">
                        {formatDate(item.created_at)}
                      </td>
                      <td className="px-5 py-4 text-right">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            href={`/analysis/${item.analysis_id}`}
                            className="rounded-lg border border-[#252A3A] bg-[#10121A] p-2 text-[#06B6D4] hover:border-[#06B6D4]"
                            title="Open Analysis"
                          >
                            <ExternalLink className="h-4 w-4" />
                          </Link>
                          {item.status === "completed" && (
                            <>
                              <button
                                type="button"
                                onClick={() =>
                                  void api.downloadReport(item.analysis_id, "pdf")
                                }
                                className="rounded-lg border border-[#252A3A] bg-[#10121A] p-2 text-[#8B5CF6] hover:border-[#8B5CF6]"
                                title="Download PDF Report"
                              >
                                <FileText className="h-4 w-4" />
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  void api.downloadReport(item.analysis_id, "json")
                                }
                                className="rounded-lg border border-[#252A3A] bg-[#10121A] p-2 text-[#06B6D4] hover:border-[#06B6D4]"
                                title="Download JSON Report"
                              >
                                <FileJson className="h-4 w-4" />
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  void api.downloadBundle(item.analysis_id)
                                }
                                className="rounded-lg border border-[#252A3A] bg-[#10121A] p-2 text-[#22C55E] hover:border-[#22C55E]"
                                title="Download Full ZIP Bundle"
                              >
                                <Archive className="h-4 w-4" />
                              </button>
                            </>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDelete(item.analysis_id)}
                            disabled={busyId === item.analysis_id}
                            className="rounded-lg border border-[#252A3A] bg-[#10121A] p-2 text-[#94A3B8] hover:border-[#EF4444] hover:text-[#EF4444]"
                            title="Delete Analysis"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}

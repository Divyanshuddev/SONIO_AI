"use client";

import React, { useCallback, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  FileAudio,
  Loader2,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import {
  addLocalAnalysisId,
  api,
  resolveApiUrl,
  uploadAudioWithProgress,
} from "@/lib/api";
import { formatBytes, formatTime } from "@/lib/format";
import type { AudioUploadResponse } from "@/types/analysis";

const ALLOWED_EXTENSIONS = [
  ".mp3",
  ".wav",
  ".flac",
  ".m4a",
  ".ogg",
  ".aac",
  ".opus",
  ".webm",
];
const MAX_SIZE_BYTES = 100 * 1024 * 1024;

export function AudioUploader() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [uploaded, setUploaded] = useState<AudioUploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const validateAndUpload = useCallback(async (file: File) => {
    setError(null);
    setUploaded(null);
    setUploadProgress(0);

    const ext = "." + (file.name.split(".").pop()?.toLowerCase() || "");
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setError(
        `Unsupported file format (${ext}). Please upload MP3, WAV, FLAC, M4A, OGG, or AAC.`
      );
      return;
    }

    if (file.size <= 0) {
      setError("Selected audio file is empty.");
      return;
    }

    if (file.size > MAX_SIZE_BYTES) {
      setError("File exceeds the 100 MB upload limit.");
      return;
    }

    setSelectedFile(file);
    setUploading(true);
    try {
      const res = await uploadAudioWithProgress(file, (pct) =>
        setUploadProgress(pct)
      );
      setUploaded(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to upload audio file."
      );
    } finally {
      setUploading(false);
    }
  }, []);

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void validateAndUpload(file);
  };

  const handleStartAnalysis = async () => {
    if (!uploaded) return;
    setError(null);
    setStarting(true);
    try {
      const job = await api.startAnalysis(uploaded.audio_id);
      addLocalAnalysisId(job.analysis_id);
      router.push(`/analysis/${job.analysis_id}`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start analysis job."
      );
      setStarting(false);
    }
  };

  const reset = () => {
    setSelectedFile(null);
    setUploaded(null);
    setUploadProgress(0);
    setError(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="studio-card p-6 sm:p-8 glow-purple">
      <input
        ref={inputRef}
        type="file"
        accept=".mp3,.wav,.flac,.m4a,.ogg,.aac,.opus,.webm,audio/*"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void validateAndUpload(file);
        }}
      />

      {!uploaded && !uploading && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 sm:p-10 text-center transition-all ${
            dragActive
              ? "border-[#06B6D4] bg-[#06B6D4]/10"
              : "border-[#252A3A] bg-[#10121A] hover:border-[#8B5CF6]/70 hover:bg-[#151824]"
          }`}
        >
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#8B5CF6]/25 to-[#06B6D4]/25 border border-[#8B5CF6]/40">
            <UploadCloud className="h-7 w-7 text-[#06B6D4]" />
          </div>
          <h3 className="text-lg font-semibold text-[#F8FAFC]">
            Drop your song here or browse files
          </h3>
          <p className="mt-1.5 text-sm text-[#94A3B8]">
            Supports MP3, WAV, FLAC, M4A, OGG, and AAC up to 100 MB
          </p>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
            className="mt-5 inline-flex items-center gap-2 rounded-xl border border-[#252A3A] bg-[#1B2030] px-5 py-2.5 text-sm font-medium text-[#F8FAFC] transition-colors hover:border-[#8B5CF6]"
          >
            <FileAudio className="h-4 w-4 text-[#8B5CF6]" />
            Select Audio File
          </button>
        </div>
      )}

      {uploading && selectedFile && (
        <div className="rounded-2xl border border-[#252A3A] bg-[#10121A] p-6">
          <div className="flex items-center justify-between gap-4 mb-3">
            <div className="flex items-center gap-3 min-w-0">
              <Loader2 className="h-5 w-5 animate-spin text-[#06B6D4] shrink-0" />
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-[#F8FAFC]">
                  Uploading {selectedFile.name}
                </p>
                <p className="text-xs text-[#94A3B8]">
                  {formatBytes(selectedFile.size)} ·{" "}
                  {uploadProgress >= 100
                    ? "Extracting audio metadata & waveform preview..."
                    : "Uploading audio to server..."}
                </p>
              </div>
            </div>
            <span className="font-mono text-sm text-[#06B6D4]">
              {uploadProgress}%
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-[#252A3A]">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] transition-all duration-150"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        </div>
      )}

      {uploaded && (
        <div className="rounded-2xl border border-[#22C55E]/40 bg-[#10121A] p-5 sm:p-6 space-y-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3 min-w-0">
              <CheckCircle2 className="h-5 w-5 text-[#22C55E] mt-0.5 shrink-0" />
              <div className="min-w-0">
                <h4 className="truncate text-base font-semibold text-[#F8FAFC]">
                  {uploaded.original_name}
                </h4>
                <p className="mt-1 text-xs font-mono text-[#94A3B8]">
                  Duration: <span className="text-[#F8FAFC]">{formatTime(uploaded.duration_seconds)}</span> · Size:{" "}
                  <span className="text-[#F8FAFC]">{formatBytes(uploaded.file_size_bytes)}</span> ·{" "}
                  {uploaded.sample_rate} Hz · {uploaded.channels}ch
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={reset}
              className="rounded-lg border border-[#252A3A] bg-[#151824] p-1.5 text-[#94A3B8] hover:text-[#F8FAFC]"
              aria-label="Remove uploaded file"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Mini waveform preview */}
          <div className="flex h-12 items-center gap-[2px] rounded-xl border border-[#252A3A] bg-[#08090D] px-3">
            {uploaded.waveform_peaks.slice(0, 120).map((pk, i) => (
              <div
                key={i}
                className="flex-1 rounded-full bg-gradient-to-t from-[#8B5CF6] to-[#06B6D4]"
                style={{ height: `${Math.max(12, pk * 90)}%` }}
              />
            ))}
          </div>

          {/* Native dark audio preview */}
          <audio
            controls
            src={resolveApiUrl(uploaded.stream_url)}
            className="w-full h-10 rounded-lg"
          />

          <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
            <button
              type="button"
              onClick={reset}
              className="rounded-xl border border-[#252A3A] bg-[#151824] px-4 py-2.5 text-sm font-medium text-[#94A3B8] hover:text-[#F8FAFC]"
            >
              Choose Another Song
            </button>
            <button
              type="button"
              onClick={handleStartAnalysis}
              disabled={starting}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-6 py-3 text-sm font-semibold text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/30 transition-opacity hover:opacity-90 disabled:opacity-60"
            >
              {starting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Starting Pipeline...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Start AI Music Analysis
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3.5 text-sm text-[#EF4444]">
          <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}

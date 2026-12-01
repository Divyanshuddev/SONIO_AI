"use client";
import React from "react";
import { Cpu, Download, Layers, Mic } from "lucide-react";
import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { AudioUploader } from "@/components/upload/AudioUploader";
import { useStudio } from "@/components/providers/StudioProvider";

export default function AnalyzePage() {
  const { capabilities } = useStudio();

  return (
    <div className="min-h-screen flex flex-col bg-[#08090D] text-[#F8FAFC]">
      <Navbar />
      <main className="flex-1 mx-auto w-full max-w-5xl px-4 py-12 sm:px-6 lg:px-8 space-y-8">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-[#06B6D4]">
            SONIQ AI Open Source Studio
          </p>
          <h1 className="mt-2 text-3xl sm:text-4xl font-bold text-[#F8FAFC]">
            Upload & Analyze Any Track
          </h1>
          <p className="mt-2 text-sm sm:text-base text-[#94A3B8]">
            No account or login required. Upload an audio file to run real-time
            MIR processing, chord & key analysis, song structure, vocal
            transcription, Demucs stem separation, and download full reports.
          </p>
        </div>

        <AudioUploader />

        {capabilities && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <CapPill
              icon={Cpu}
              label="MIR Engine"
              value="Librosa + SciPy"
              detail={
                capabilities.essentia_available
                  ? "Essentia active"
                  : "Essentia cp311 wheel unavailable; Librosa/SciPy MIR active"
              }
            />
            <CapPill
              icon={Layers}
              label="Stem Separation"
              value={capabilities.demucs_available ? "Demucs Ready" : "Unavailable"}
              detail={capabilities.demucs_models.join(", ") || "Not installed"}
            />
            <CapPill
              icon={Mic}
              label="Vocal ASR"
              value={capabilities.whisper_available ? "Faster-Whisper Ready" : "Disabled"}
              detail="Real speech/lyric transcription when vocals are present"
            />
            <CapPill
              icon={Download}
              label="Database & Export"
              value={
                capabilities.database_mode === "neon-postgres"
                  ? "Neon PostgreSQL"
                  : "Local SQLite"
              }
              detail={`No login · PDF, JSON, CSV & ZIP · Max ${capabilities.max_upload_mb} MB`}
            />
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}

function CapPill({
  icon: Icon,
  label,
  value,
  detail,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <div className="studio-card p-4">
      <div className="flex items-center gap-2 text-xs font-mono text-[#94A3B8]">
        <Icon className="h-4 w-4 text-[#06B6D4]" />
        {label}
      </div>
      <div className="mt-1.5 text-sm font-bold text-[#F8FAFC]">{value}</div>
      <div className="mt-1 text-xs text-[#94A3B8]">{detail}</div>
    </div>
  );
}

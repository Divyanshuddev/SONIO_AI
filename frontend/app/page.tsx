"use client";

import React, { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Activity,
  Archive,
  ArrowRight,
  AudioWaveform,
  Check,
  ChevronDown,
  Code2,
  Download,
  Layers,
  Mic,
  Music2,
  Sliders,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { Footer } from "@/components/layout/Footer";
import { Navbar } from "@/components/layout/Navbar";
import { HeroWaveform } from "@/components/audio/HeroWaveform";
import { AudioUploader } from "@/components/upload/AudioUploader";

const FEATURES = [
  {
    icon: Music2,
    title: "AI Instrument Detection",
    desc: "Profiles drums, bass, chordal keys/guitar, pads, and leads across time intervals with transparent acoustic confidence scores.",
  },
  {
    icon: Sparkles,
    title: "Advanced Music Theory",
    desc: "Krumhansl-Schmuckler key and mode detection, scale note mapping, melodic contour, and bassline pitch tracking.",
  },
  {
    icon: AudioWaveform,
    title: "Chord & Melody Analysis",
    desc: "Beat-synchronous CQT chroma chord recognition with Roman numeral progressions and clickable timestamps.",
  },
  {
    icon: Activity,
    title: "BPM & Rhythm Detection",
    desc: "Tempo estimation, beat grid, downbeats, swing/groove ratio, onset density, and local tempo shift tracking.",
  },
  {
    icon: AudioWaveform,
    title: "Song Structure Detection",
    desc: "Segments Intro, Verse, Pre-Chorus, Chorus, Bridge, Drop, and Outro sections using timbral novelty curves.",
  },
  {
    icon: Layers,
    title: "AI Audio Stem Separation",
    desc: "Real Meta Demucs neural separation into Vocals, Drums, Bass, Guitar, Piano, and Other with a multitrack mixer.",
  },
  {
    icon: Mic,
    title: "Vocal Analysis & Lyrics",
    desc: "Detects vocal activity, pitch register in Hz, and runs Faster-Whisper transcription without fabricating lyrics.",
  },
  {
    icon: Sliders,
    title: "Music Production Analysis",
    desc: "Estimates stereo width, L/R panning, RT60 reverb decay, delay echoes, crest factor compression, and 7-band EQ.",
  },
];

const STEPS = [
  {
    num: "01",
    title: "Upload Any Audio Track",
    desc: "Drag and drop MP3, WAV, FLAC, M4A, OGG, or AAC up to 100 MB — zero sign-up or login required.",
  },
  {
    num: "02",
    title: "Real Background MIR Pipeline",
    desc: "FastAPI workers decode the waveform and run Librosa, SciPy, and Whisper across 8 live stages.",
  },
  {
    num: "03",
    title: "Inspect Interactive Timelines",
    desc: "Click any chord, beat, section, instrument interval, or lyric line to seek the custom DAW player.",
  },
  {
    num: "04",
    title: "Separate Stems & Download Results",
    desc: "Isolate stems with Demucs and export PDF reports, JSON, CSV timelines, WAV stems, or a complete ZIP bundle.",
  },
];

const OPEN_HIGHLIGHTS = [
  {
    icon: Sparkles,
    badge: "No Sign-Up",
    title: "100% Open Access",
    desc: "Every analysis engine, interactive dashboard tab, and Demucs stem separator is unlocked immediately with no accounts or paywalls.",
    bullets: [
      "No login, registration, or credit card",
      "Real-time 8-stage async pipeline",
      "Browser-local recent track history",
    ],
  },
  {
    icon: Download,
    badge: "Instant Export",
    title: "Download Final Results",
    desc: "Export everything computed for your track directly to disk in producer- and researcher-ready formats.",
    bullets: [
      "Studio PDF report (overview, theory, production)",
      "Machine-readable JSON & CSV timelines",
      "WAV stems + one-click full ZIP bundle",
    ],
    highlight: true,
  },
  {
    icon: Code2,
    badge: "MIT Open Source",
    title: "Deploy Anywhere",
    desc: "Clean modular architecture ready for Next.js on Vercel and FastAPI + Librosa + Demucs on Render.",
    bullets: [
      "Next.js App Router frontend (Vercel-ready)",
      "FastAPI Python backend (Render Blueprint included)",
      "Transparent acoustic confidence & labels",
    ],
  },
];

const FAQS = [
  {
    q: "Are chord progressions, instruments, and mix metrics real?",
    a: "Yes. Every metric is computed directly from your uploaded audio using Librosa, SciPy, NumPy, Faster-Whisper, and Demucs. Where a full stereo mix cannot yield ground-truth MIDI or DAW plugin settings, SONIQ AI explicitly labels outputs as acoustic estimates.",
  },
  {
    q: "How does AI stem separation work?",
    a: "Stem separation runs Meta's Demucs neural network (htdemucs 4-stem or htdemucs_6s 6-stem) asynchronously on the Python backend, writing real WAV files you can solo, mute, balance, and download individually or inside the ZIP bundle.",
  },
  {
    q: "What audio formats are supported?",
    a: "MP3, WAV, FLAC, M4A, OGG, and AAC up to 100 MB, decoded via SoundFile and FFmpeg.",
  },
  {
    q: "Do I need an account to analyze tracks or download reports?",
    a: "No. SONIQ AI is completely open source with zero authentication. Upload a song, inspect the full analysis, separate stems, and download PDF, JSON, CSV, WAV stems, or the complete ZIP bundle right away.",
  },
];

export default function HomePage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <div className="min-h-screen flex flex-col bg-[#08090D] text-[#F8FAFC]">
      <Navbar />

      <main className="flex-1">
        {/* HERO SECTION */}
        <section className="relative mx-auto max-w-7xl px-4 pt-14 pb-16 sm:px-6 lg:px-8 lg:pt-20">
          <div className="text-center max-w-4xl mx-auto">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="inline-flex items-center gap-2 rounded-full border border-[#252A3A] bg-[#151824] px-4 py-1.5 text-xs font-mono text-[#06B6D4]"
            >
              <Sparkles className="h-3.5 w-3.5 text-[#8B5CF6]" />
              OPEN SOURCE AI MUSIC INTELLIGENCE & STEM LAB
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.05 }}
              className="mt-6 text-4xl font-extrabold tracking-tight text-[#F8FAFC] sm:text-6xl leading-[1.08]"
            >
              Understand Every Sound.{" "}
              <span className="bg-gradient-to-r from-[#8B5CF6] via-[#06B6D4] to-[#8B5CF6] bg-clip-text text-transparent">
                Discover Every Detail.
              </span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.1 }}
              className="mt-5 text-base sm:text-xl text-[#94A3B8] max-w-2xl mx-auto leading-relaxed"
            >
              Upload any song without signing up and let AI uncover its
              instruments, melodies, chords, rhythm, musical structure, stems,
              and downloadable production reports.
            </motion.p>

            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.15 }}
              className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-4"
            >
              <a
                href="#uploader"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-7 py-3.5 text-sm font-semibold text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/30 transition-opacity hover:opacity-90"
              >
                <UploadCloud className="h-4 w-4" />
                Analyze Your Song
              </a>
              <a
                href="#features"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl border border-[#252A3A] bg-[#151824] px-7 py-3.5 text-sm font-semibold text-[#F8FAFC] transition-colors hover:border-[#8B5CF6]/70"
              >
                Explore Features
                <ArrowRight className="h-4 w-4 text-[#06B6D4]" />
              </a>
            </motion.div>
          </div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.2 }}
            className="mt-12"
          >
            <HeroWaveform />
          </motion.div>

          {/* Interactive Upload Area */}
          <div id="uploader" className="mt-12 mx-auto max-w-3xl scroll-mt-24">
            <AudioUploader />
          </div>
        </section>

        {/* 8 FEATURE SECTIONS */}
        <section
          id="features"
          className="border-t border-[#252A3A] bg-[#10121A]/70 py-20 scroll-mt-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="text-center max-w-2xl mx-auto">
              <p className="text-xs font-mono uppercase tracking-widest text-[#06B6D4]">
                Deep Acoustic & Musical Decomposition
              </p>
              <h2 className="mt-2 text-3xl sm:text-4xl font-bold text-[#F8FAFC]">
                Eight Specialized Analysis Engines
              </h2>
              <p className="mt-3 text-sm sm:text-base text-[#94A3B8]">
                Every upload passes through a transparent signal-processing and
                neural separation suite inspired by pro DAWs.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {FEATURES.map((feat, idx) => {
                const Icon = feat.icon;
                return (
                  <div
                    key={feat.title}
                    className="studio-card p-6 transition-all hover:border-[#8B5CF6]/60 hover:-translate-y-0.5"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6]/20 to-[#06B6D4]/20 border border-[#8B5CF6]/30">
                        <Icon className="h-5 w-5 text-[#06B6D4]" />
                      </div>
                      <span className="text-xs font-mono text-[#94A3B8]">
                        0{idx + 1}
                      </span>
                    </div>
                    <h3 className="mt-4 text-base font-semibold text-[#F8FAFC]">
                      {feat.title}
                    </h3>
                    <p className="mt-2 text-sm text-[#94A3B8] leading-relaxed">
                      {feat.desc}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* HOW IT WORKS */}
        <section id="workflow" className="py-20 scroll-mt-16">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-12">
              <div>
                <p className="text-xs font-mono uppercase tracking-widest text-[#8B5CF6]">
                  Asynchronous Architecture
                </p>
                <h2 className="mt-2 text-3xl font-bold text-[#F8FAFC]">
                  How SONIQ AI Processes Your Track
                </h2>
              </div>
              <Link
                href="/analyze"
                className="inline-flex items-center gap-2 text-sm font-semibold text-[#06B6D4] hover:underline"
              >
                Open Full Studio Uploader <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {STEPS.map((st) => (
                <div key={st.num} className="studio-card p-6 relative">
                  <div className="text-3xl font-extrabold font-mono text-[#8B5CF6]/40">
                    {st.num}
                  </div>
                  <h3 className="mt-3 text-base font-semibold text-[#F8FAFC]">
                    {st.title}
                  </h3>
                  <p className="mt-2 text-sm text-[#94A3B8] leading-relaxed">
                    {st.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* OPEN SOURCE & EXPORTS */}
        <section
          id="open-source"
          className="border-t border-[#252A3A] bg-[#10121A]/70 py-20 scroll-mt-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="text-center max-w-2xl mx-auto">
              <p className="text-xs font-mono uppercase tracking-widest text-[#06B6D4]">
                Open Source · Zero Authentication
              </p>
              <h2 className="mt-2 text-3xl sm:text-4xl font-bold text-[#F8FAFC]">
                Free Forever. Instant Final Result Downloads.
              </h2>
              <p className="mt-3 text-sm text-[#94A3B8]">
                Built for the audio community — jump straight into analysis and
                download every report and separated stem without creating an account.
              </p>
            </div>

            <div className="mt-12 grid grid-cols-1 lg:grid-cols-3 gap-6">
              {OPEN_HIGHLIGHTS.map((card) => {
                const Icon = card.icon;
                return (
                  <div
                    key={card.title}
                    className={`studio-card p-7 flex flex-col justify-between ${
                      card.highlight
                        ? "border-[#8B5CF6] glow-purple bg-[#1B2030]"
                        : ""
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6]/20 to-[#06B6D4]/20 border border-[#8B5CF6]/30">
                          <Icon className="h-5 w-5 text-[#06B6D4]" />
                        </div>
                        <span className="rounded-full border border-[#252A3A] bg-[#10121A] px-3 py-1 text-xs font-mono text-[#06B6D4]">
                          {card.badge}
                        </span>
                      </div>
                      <h3 className="mt-4 text-xl font-bold text-[#F8FAFC]">
                        {card.title}
                      </h3>
                      <p className="mt-2 text-sm text-[#94A3B8]">{card.desc}</p>

                      <ul className="mt-6 space-y-3">
                        {card.bullets.map((b) => (
                          <li
                            key={b}
                            className="flex items-start gap-2.5 text-sm text-[#F8FAFC]"
                          >
                            <Check className="h-4 w-4 text-[#22C55E] mt-0.5 shrink-0" />
                            <span>{b}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <Link
                      href="/analyze"
                      className={`mt-8 w-full inline-flex items-center justify-center gap-2 rounded-xl py-3 text-sm font-semibold transition-all ${
                        card.highlight
                          ? "bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] text-[#F8FAFC] hover:opacity-90"
                          : "border border-[#252A3A] bg-[#10121A] text-[#F8FAFC] hover:border-[#8B5CF6]"
                      }`}
                    >
                      <Archive className="h-4 w-4" />
                      Launch Open Studio
                    </Link>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section id="faq" className="py-20 scroll-mt-16">
          <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
            <h2 className="text-3xl font-bold text-center text-[#F8FAFC] mb-10">
              Frequently Asked Questions
            </h2>
            <div className="space-y-3">
              {FAQS.map((item, idx) => {
                const open = openFaq === idx;
                return (
                  <div key={idx} className="studio-card overflow-hidden">
                    <button
                      type="button"
                      onClick={() => setOpenFaq(open ? null : idx)}
                      className="w-full flex items-center justify-between gap-4 p-5 text-left"
                    >
                      <span className="text-sm sm:text-base font-semibold text-[#F8FAFC]">
                        {item.q}
                      </span>
                      <ChevronDown
                        className={`h-4 w-4 text-[#94A3B8] transition-transform ${
                          open ? "rotate-180 text-[#06B6D4]" : ""
                        }`}
                      />
                    </button>
                    {open && (
                      <div className="border-t border-[#252A3A] px-5 py-4 text-sm text-[#94A3B8] leading-relaxed">
                        {item.a}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}

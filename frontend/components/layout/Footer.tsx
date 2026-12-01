import Link from "next/link";
import { AudioWaveform } from "lucide-react";

const CURRENT_YEAR = 2026;

export function Footer() {
  return (
    <footer className="mt-auto border-t border-[#252A3A] bg-[#08090D]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#8B5CF6] to-[#06B6D4]">
                <AudioWaveform className="h-4 w-4 text-[#F8FAFC]" />
              </div>
              <span className="text-base font-bold text-[#F8FAFC]">
                SONIQ <span className="text-[#06B6D4]">AI</span>
              </span>
            </div>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-[#94A3B8]">
              Open-source AI music intelligence laboratory built for producers,
              sound designers, musicians, and audio engineers. Real signal
              processing, transparent confidence metrics, and Demucs neural stem
              separation — with zero sign-up required.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Platform
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-[#94A3B8]">
              <li>
                <Link href="/analyze" className="hover:text-[#F8FAFC]">
                  Analyze Studio
                </Link>
              </li>
              <li>
                <Link href="/#features" className="hover:text-[#F8FAFC]">
                  Capabilities
                </Link>
              </li>
              <li>
                <Link href="/#open-source" className="hover:text-[#F8FAFC]">
                  Open Source & Exports
                </Link>
              </li>
              <li>
                <Link href="/dashboard" className="hover:text-[#F8FAFC]">
                  Recent Tracks
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Exports & Info
            </h3>
            <ul className="mt-3 space-y-2 text-sm text-[#94A3B8]">
              <li>
                <Link href="/#workflow" className="hover:text-[#F8FAFC]">
                  How It Works
                </Link>
              </li>
              <li>
                <Link href="/#faq" className="hover:text-[#F8FAFC]">
                  Technical FAQ
                </Link>
              </li>
              <li>
                <span className="text-[#94A3B8]/80">
                  PDF · JSON · CSV · ZIP Stems
                </span>
              </li>
              <li>
                <span className="text-[#06B6D4] font-mono text-xs">
                  MIT Open Source
                </span>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-[#252A3A] pt-6 text-xs text-[#94A3B8] sm:flex-row sm:items-center">
          <p>
            © {CURRENT_YEAR} SONIQ AI (Open Source). All audio analysis metrics
            clearly distinguish acoustic estimates from ground-truth stems or MIDI.
          </p>
          <p className="font-mono text-[#94A3B8]">
            Dark Studio Engine v1.0
          </p>
        </div>
      </div>
    </footer>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AudioWaveform, History, Menu, X } from "lucide-react";

export function Navbar() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinks = [
    { href: "/#features", label: "Features" },
    { href: "/#workflow", label: "How It Works" },
    { href: "/#open-source", label: "Open Source" },
    { href: "/#faq", label: "FAQ" },
  ];

  return (
    <header className="sticky top-0 z-50 border-b border-[#252A3A] bg-[#08090D]/85 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#06B6D4] shadow-lg shadow-[#8B5CF6]/25">
            <AudioWaveform className="h-5 w-5 text-[#F8FAFC]" />
          </div>
          <div className="flex flex-col">
            <span className="text-base font-bold tracking-tight text-[#F8FAFC]">
              SONIQ <span className="text-[#06B6D4]">AI</span>
            </span>
            <span className="text-[10px] font-mono uppercase tracking-widest text-[#94A3B8]">
              Open Source Music Lab
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-[#94A3B8]">
          {navLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="transition-colors hover:text-[#F8FAFC]"
            >
              {item.label}
            </Link>
          ))}
          <Link
            href="/analyze"
            className={`transition-colors hover:text-[#F8FAFC] ${
              pathname === "/analyze" ? "text-[#8B5CF6]" : ""
            }`}
          >
            Studio
          </Link>
        </nav>

        <div className="hidden md:flex items-center gap-3">
          <Link
            href="/dashboard"
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors ${
              pathname === "/dashboard"
                ? "border-[#8B5CF6] bg-[#8B5CF6]/15 text-[#F8FAFC]"
                : "border-[#252A3A] bg-[#151824] text-[#F8FAFC] hover:border-[#8B5CF6]/60"
            }`}
          >
            <History className="h-4 w-4 text-[#06B6D4]" />
            Recent Tracks
          </Link>
          <Link
            href="/analyze"
            className="rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-4 py-2 text-sm font-semibold text-[#F8FAFC] shadow-lg shadow-[#8B5CF6]/25 transition-opacity hover:opacity-90"
          >
            Analyze Song
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="md:hidden rounded-xl border border-[#252A3A] bg-[#151824] p-2 text-[#F8FAFC]"
          aria-label="Toggle navigation menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-[#252A3A] bg-[#10121A] px-4 py-4 space-y-3">
          {navLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className="block rounded-lg px-3 py-2 text-sm text-[#94A3B8] hover:bg-[#151824] hover:text-[#F8FAFC]"
            >
              {item.label}
            </Link>
          ))}
          <Link
            href="/dashboard"
            onClick={() => setMobileOpen(false)}
            className="block rounded-lg px-3 py-2 text-sm text-[#F8FAFC] bg-[#151824]"
          >
            Recent Tracks
          </Link>
          <Link
            href="/analyze"
            onClick={() => setMobileOpen(false)}
            className="block rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#06B6D4] px-3 py-2.5 text-center text-sm font-semibold text-[#F8FAFC]"
          >
            Analyze Song
          </Link>
        </div>
      )}
    </header>
  );
}

import type { Metadata } from "next";
import "./globals.css";
import { StudioProvider } from "@/components/providers/StudioProvider";

export const metadata: Metadata = {
  title: "SONIQ AI — Open Source AI Music Analyzer & Stem Studio",
  description:
    "Open-source audio intelligence lab. Upload any song without sign-up to uncover instruments, melodies, chords, rhythm, structure, vocals, stems, and download full reports.",
  openGraph: {
    title: "SONIQ AI — Open Source AI Music Analyzer",
    description:
      "Upload any song and uncover instruments, chords, rhythm, structure, stems, and production secrets — 100% open source with instant downloads.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className="dark h-full antialiased"
      style={{ colorScheme: "dark" }}
    >
      <body
        className="min-h-full bg-[#08090D] text-[#F8FAFC] flex flex-col selection:bg-[#8B5CF6]/30 selection:text-[#F8FAFC]"
        style={{
          fontFamily:
            "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        }}
      >
        <StudioProvider>{children}</StudioProvider>
      </body>
    </html>
  );
}

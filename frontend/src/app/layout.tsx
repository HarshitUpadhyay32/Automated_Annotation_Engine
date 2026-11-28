import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Physics Wallah (PW) • Automated Annotation Studio',
  description:
    'Convert teacher narration + question image into a synchronized educational video with progressive annotations using the Physics Wallah visual identity.',
  keywords: ['Physics Wallah', 'PW', 'education', 'annotation', 'AI', 'video', 'teaching'],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-white text-[#1A1A2E] font-sans antialiased min-h-screen">
        {/* ── Top navbar ─────────────────────────────────────────────────────── */}
        <header className="sticky top-0 z-50 border-b border-[#EAECEF] bg-white/95 backdrop-blur-md">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
            {/* Logo */}
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-[#1A1A2E] flex items-center justify-center flex-shrink-0">
                <span className="font-extrabold text-white text-xs tracking-tight">PW</span>
              </div>
              <div>
                <span className="font-bold text-[#1A1A2E] text-sm tracking-tight">
                  Physics Wallah
                </span>
                <p className="text-[11px] text-[#6B7280] -mt-0.5">
                  Automated Annotation Engine
                </p>
              </div>
            </div>

            {/* Navigation steps */}
            <nav className="hidden md:flex items-center gap-1 text-sm text-[#6B7280]">
              <a href="#upload" className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#5A4BDA] text-white text-xs font-semibold">
                <span className="w-4.5 h-4.5 text-[11px]">❶</span>
                Upload / Record
              </a>
              <span className="text-[#D2CCFF] mx-0.5">›</span>
              <a href="#transcript" className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium hover:bg-[#F5F4FF] transition-colors">
                <span className="text-[11px] text-[#6B7280]">❷</span>
                Whisper
              </a>
              <span className="text-[#D2CCFF] mx-0.5">›</span>
              <a href="#preview" className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium hover:bg-[#F5F4FF] transition-colors">
                <span className="text-[11px] text-[#6B7280]">❸</span>
                Gemini & SVG
              </a>
              <span className="text-[#D2CCFF] mx-0.5">›</span>
              <a href="#video" className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium hover:bg-[#F5F4FF] transition-colors">
                <span className="text-[11px] text-[#6B7280]">❹</span>
                MP4 Video
              </a>
            </nav>

            {/* Status indicator */}
            <div className="flex items-center gap-2 text-xs px-3 py-1.5 rounded-full border border-[#EAECEF] bg-white">
              <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
              <span className="text-[#1A1A2E] font-medium hidden sm:inline">PW Engine Ready</span>
            </div>
          </div>
        </header>

        {/* ── Main content ───────────────────────────────────────────────────── */}
        <main>{children}</main>

        {/* ── Footer ─────────────────────────────────────────────────────────── */}
        <footer className="border-t border-[#EAECEF] bg-[#FAFBFC] py-8 mt-20 text-center text-xs text-[#6B7280]">
          <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
            <p>
              <strong className="text-[#1A1A2E]">Physics Wallah (PW)</strong> • Automated Educational Annotation System
            </p>
            <div className="flex items-center gap-3">
              <span className="px-2 py-0.5 rounded-full bg-[#F5F4FF] text-[#5A4BDA] text-[11px] font-medium">Whisper</span>
              <span className="px-2 py-0.5 rounded-full bg-[#F5F4FF] text-[#5A4BDA] text-[11px] font-medium">Gemini 1.5</span>
              <span className="px-2 py-0.5 rounded-full bg-[#F5F4FF] text-[#5A4BDA] text-[11px] font-medium">SymPy</span>
              <span className="px-2 py-0.5 rounded-full bg-[#FEF9C3] text-[#854D0E] text-[11px] font-medium">FFmpeg H.264</span>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}

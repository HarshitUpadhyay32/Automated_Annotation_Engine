'use client';

import { useRef, useState } from 'react';
import type { VideoRenderStatus } from '@/types';

interface Props {
  videoStatus: VideoRenderStatus;
}

export default function VideoPlayer({ videoStatus }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);

  const togglePlay = () => {
    if (!videoRef.current) return;
    if (playing) {
      videoRef.current.pause();
    } else {
      videoRef.current.play();
    }
    setPlaying(!playing);
  };

  const toggleFullscreen = () => {
    const el = videoRef.current || containerRef.current;
    if (!el) return;
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    } else if (el.requestFullscreen) {
      el.requestFullscreen().catch(() => {});
    } else if ((el as unknown as { webkitEnterFullscreen?: () => void }).webkitEnterFullscreen) {
      (el as unknown as { webkitEnterFullscreen: () => void }).webkitEnterFullscreen();
    }
  };

  const isReady = videoStatus.status === 'completed' && videoStatus.videoUrl;
  const isRendering = videoStatus.status === 'rendering' || (videoStatus.progress > 0 && videoStatus.status !== 'completed' && videoStatus.status !== 'failed');
  const isFailed = videoStatus.status === 'failed';

  return (
    <div className="card animate-fade-in space-y-5" id="video">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="section-title">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5 text-[#5A4BDA]">
              <polygon points="23 7 16 12 23 17 23 7" />
              <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
            </svg>
            <span>Rendered Physics Wallah Educational Video</span>
          </h2>
          <p className="text-xs text-[#4B5563] mt-0.5">
            Output: H.264 Video · AAC Audio · 30 FPS · 1280x720 HD MP4
          </p>
        </div>
        {isReady && (
          <span className="badge-pw-teal font-bold self-start sm:self-auto">
            ✓ Ready to Export
          </span>
        )}
      </div>

      {/* Rendering progress */}
      {isRendering && (
        <div className="space-y-3 p-4 rounded-xl bg-[#F8F9FB] border border-[#EAECEF]">
          <div className="flex justify-between text-sm text-[#4B5563]">
            <span className="flex items-center gap-2">
              <span className="w-3.5 h-3.5 border-2 border-[#5A4BDA]/25 border-t-[#5A4BDA] rounded-full animate-spin" />
              <span className="font-semibold text-[#111827]">Rendering MP4 with FFmpeg...</span>
            </span>
            <span className="font-mono text-[#5A4BDA] font-bold">{videoStatus.progress.toFixed(0)}%</span>
          </div>
          <div className="progress-bar">
            <div className="progress-bar-fill" style={{ width: `${videoStatus.progress}%` }} />
          </div>
          <p className="text-xs text-[#6B7280] text-center">
            Compositing progressive SVG annotations, preserving original background and teacher audio
          </p>
        </div>
      )}

      {/* Error state */}
      {isFailed && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-800">
          <p className="font-bold mb-1 text-red-900">Rendering Failed</p>
          <p className="text-sm text-red-700">{videoStatus.error || 'Unknown rendering error occurred.'}</p>
        </div>
      )}

      {/* Video player */}
      {isReady && videoStatus.videoUrl && (
        <div className="space-y-4">
          {/* Video element */}
          <div ref={containerRef} className="relative rounded-2xl overflow-hidden bg-black border-2 border-[#D2CCFF] aspect-video shadow-lg shadow-[#5A4BDA]/10">
            <video
              ref={videoRef}
              src={videoStatus.videoUrl}
              className="w-full h-full object-contain"
              onPlay={() => setPlaying(true)}
              onPause={() => setPlaying(false)}
              onEnded={() => setPlaying(false)}
              controls
            />
          </div>

          {/* Controls */}
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex gap-2">
              <button
                onClick={togglePlay}
                className="btn-secondary text-sm"
              >
                {playing ? (
                  <>
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" className="w-4 h-4">
                      <rect x="6" y="4" width="4" height="16" />
                      <rect x="14" y="4" width="4" height="16" />
                    </svg>
                    Pause Video
                  </>
                ) : (
                  <>
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" className="w-4 h-4 text-[#5A4BDA]">
                      <polygon points="5 3 19 12 5 21 5 3" />
                    </svg>
                    Play Video
                  </>
                )}
              </button>
              <button
                onClick={toggleFullscreen}
                className="btn-secondary text-sm"
                title="View video in full screen"
              >
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.2" className="w-4 h-4 text-[#5A4BDA]">
                  <polyline points="15 3 21 3 21 9" />
                  <polyline points="9 21 3 21 3 15" />
                  <line x1="21" y1="3" x2="14" y2="10" />
                  <line x1="3" y1="21" x2="10" y2="14" />
                </svg>
                Full Screen
              </button>
            </div>

            {/* Download */}
            {videoStatus.downloadUrl && (
              <a
                href={videoStatus.downloadUrl}
                download="pw_educational_annotation.mp4"
                className="btn-accent-yellow"
              >
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5" className="w-4 h-4">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="7 10 12 15 17 10" />
                  <line x1="12" y1="15" x2="12" y2="3" />
                </svg>
                Download Educational MP4
              </a>
            )}
          </div>

          {/* Success banner */}
          <div className="p-3.5 rounded-xl bg-[#E6F4F1] border border-[#99D5C9] text-[#024148] text-sm flex items-center gap-3">
            <span className="text-xl">🎓</span>
            <div>
              <p className="font-semibold text-[#024148]">Physics Wallah Video Successfully Generated!</p>
              <p className="text-xs text-[#024148]/80">
                Annotations appear progressively in sync with teacher speech. Mathematical steps validated via SymPy.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

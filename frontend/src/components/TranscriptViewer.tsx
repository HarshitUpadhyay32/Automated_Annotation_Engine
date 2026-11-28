'use client';

import { useState } from 'react';
import { updateTranscript } from '@/services/api';
import type { Transcript, TranscriptSegment } from '@/types';

interface Props {
  transcript: Transcript;
  sessionId: string;
  onUpdate: (updated: Transcript) => void;
}

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${s.toFixed(1).padStart(4, '0')}`;
}

export default function TranscriptViewer({ transcript, sessionId, onUpdate }: Props) {
  const [segments, setSegments] = useState<TranscriptSegment[]>(transcript.segments);
  const [editing, setEditing] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleTextChange = (id: number, text: string) => {
    setSegments((prev) => prev.map((s) => (s.id === id ? { ...s, text } : s)));
    setSaved(false);
  };

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await updateTranscript(sessionId, segments);
      onUpdate(updated);
      setSaved(true);
      setEditing(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  const hasChanges = JSON.stringify(segments) !== JSON.stringify(transcript.segments);

  return (
    <div className="card animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <div>
          <h2 className="section-title">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5 text-[#5A4BDA]">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="16" y1="13" x2="8" y2="13" />
              <line x1="16" y1="17" x2="8" y2="17" />
            </svg>
            <span>Whisper Speech-to-Text Transcription</span>
          </h2>
          <p className="text-xs text-[#4B5563] mt-0.5">
            {segments.length} progressive segments · {formatTime(transcript.duration)} total audio duration · {transcript.language.toUpperCase()}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {hasChanges && (
            <span className="badge-pw-yellow">Unsaved changes</span>
          )}
          {saved && !hasChanges && (
            <span className="badge-pw-teal">✓ Saved to timeline</span>
          )}
          <button
            onClick={handleSave}
            disabled={!hasChanges || saving}
            className="btn-secondary text-xs"
          >
            {saving ? (
              <>
                <span className="w-3.5 h-3.5 border-2 border-current/30 border-t-current rounded-full animate-spin" />
                Saving...
              </>
            ) : '💾 Save corrections'}
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Segment list */}
      <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
        {segments.map((seg) => (
          <div
            key={seg.id}
            className={`flex gap-3 p-3 rounded-xl transition-all cursor-pointer group ${
              editing === seg.id
                ? 'bg-[#F5F4FF] border border-[#5A4BDA]'
                : 'bg-[#F8F9FB] hover:bg-[#F5F4FF]/60 border border-[#EAECEF]'
            }`}
            onClick={() => setEditing(seg.id)}
          >
            {/* Timestamp badge */}
            <div className="flex flex-col gap-0.5 min-w-[76px] sm:min-w-[80px]">
              <span className="text-[11px] text-[#5A4BDA] font-mono font-semibold">{formatTime(seg.start)}</span>
              <span className="text-[10px] text-[#6B7280] font-mono">→ {formatTime(seg.end)}</span>
            </div>

            {/* Text */}
            <div className="flex-1 min-w-0">
              {editing === seg.id ? (
                <textarea
                  value={seg.text}
                  onChange={(e) => handleTextChange(seg.id, e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  className="input-field text-sm resize-none min-h-[60px]"
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === 'Escape') setEditing(null);
                    if (e.key === 'Enter' && e.ctrlKey) setEditing(null);
                  }}
                />
              ) : (
                <p className="text-sm text-[#1A1A2E] leading-relaxed">{seg.text}</p>
              )}
            </div>

            {/* Edit indicator */}
            {editing !== seg.id && (
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5 text-[#9CA3AF] group-hover:text-[#5A4BDA] transition-colors mt-0.5 flex-shrink-0">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
              </svg>
            )}
          </div>
        ))}
      </div>

      <p className="text-xs text-[#6B7280] mt-3 text-center">
        💡 Tip: Click any segment to correct math terminology before video compositing.
      </p>
    </div>
  );
}

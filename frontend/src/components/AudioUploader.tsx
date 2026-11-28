'use client';

import { useState, useCallback, useRef, DragEvent, useEffect } from 'react';
import { uploadAudio } from '@/services/api';
import type { UploadedFile } from '@/types';

interface Props {
  onUploaded: (file: UploadedFile) => void;
  onRemove: () => void;
  uploadedFile: UploadedFile | null;
  disabled?: boolean;
}

const ACCEPTED_EXTENSIONS = new Set([
  '.mp3', '.wav', '.m4a', '.aac', '.flac', '.ogg', '.opus',
  '.wma', '.aiff', '.aif', '.amr', '.caf', '.webm', '.mp4',
  '.3gp', '.ac3', '.dts', '.mka', '.mpeg', '.mpg', '.mpga',
]);

const ACCEPT_ATTR = [
  'audio/*',
  '.mp3,.wav,.m4a,.aac,.flac,.ogg,.opus,.wma,.aiff,.aif,.amr,.caf,.webm,.mp4,.3gp,.ac3,.dts,.mka,.mpeg,.mpg,.mpga',
  'audio/mpeg',
].join(',');

const MAX_MB = 100;

export default function AudioUploader({ onUploaded, onRemove, uploadedFile, disabled }: Props) {
  const [mode, setMode] = useState<'upload' | 'record'>('upload');
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [processingStatus, setProcessingStatus] = useState<string>('');
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [duration, setDuration] = useState<number | null>(null);

  // ── Browser Recording State ────────────────────────────────────────────────
  const [recStatus, setRecStatus] = useState<'idle' | 'recording' | 'paused' | 'stopped'>('idle');
  const [recTime, setRecTime] = useState<number>(0);
  const [recBlob, setRecBlob] = useState<Blob | null>(null);
  const [recUrl, setRecUrl] = useState<string | null>(null);
  const [micVolume, setMicVolume] = useState<number[]>([12, 22, 16, 30, 25, 40, 20, 15, 25, 12]);

  const inputRef = useRef<HTMLInputElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
        audioContextRef.current.close().catch(() => {});
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
      if (recUrl) URL.revokeObjectURL(recUrl);
    };
  }, [recUrl]);

  // Read duration when uploadedFile is set
  useEffect(() => {
    if (uploadedFile?.duration && uploadedFile.duration > 0) {
      setDuration(uploadedFile.duration);
    } else if (uploadedFile?.previewUrl && !duration) {
      const a = new Audio(uploadedFile.previewUrl);
      a.onloadedmetadata = () => {
        if (!isNaN(a.duration) && isFinite(a.duration)) {
          setDuration(a.duration);
        }
      };
    }
  }, [uploadedFile, duration]);

  const getExt = (name: string) => {
    const idx = name.lastIndexOf('.');
    return idx >= 0 ? name.slice(idx).toLowerCase() : '';
  };

  const validateFile = (file: File): string | null => {
    const ext = getExt(file.name);
    if (!ACCEPTED_EXTENSIONS.has(ext) && !file.type.startsWith('audio/')) {
      return `Unsupported audio format "${ext || file.type}". Supported: MP3, WAV, M4A, AAC, FLAC, OGG, OPUS, WMA, AIFF, AMR, CAF, WEBM.`;
    }
    if (file.size === 0) {
      return 'Selected audio file is empty (0 bytes).';
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      return `File is too large (${(file.size / 1024 / 1024).toFixed(1)} MB). Maximum: ${MAX_MB} MB.`;
    }
    return null;
  };

  const handleAudioUpload = useCallback(
    async (file: File) => {
      setError(null);
      const err = validateFile(file);
      if (err) {
        setError(err);
        return;
      }

      setUploading(true);
      setProgress(0);
      setProcessingStatus('Uploading audio...');

      try {
        const result = await uploadAudio(file, (pct) => {
          setProgress(pct);
          if (pct >= 100) {
            setProcessingStatus('Normalizing audio via FFmpeg for Whisper...');
          }
        });
        const previewUrl = URL.createObjectURL(file);
        onUploaded({ ...result, previewUrl });
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : 'Audio upload failed.');
      } finally {
        setUploading(false);
        setProcessingStatus('');
      }
    },
    [onUploaded]
  );

  const onDrop = useCallback(
    (e: DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) handleAudioUpload(file);
    },
    [handleAudioUpload]
  );

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleAudioUpload(file);
    e.target.value = '';
  };

  // ── Direct Web Microphone Recording Implementation ────────────────────────
  const startRecording = async () => {
    setError(null);
    audioChunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;

      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioContextRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      source.connect(analyser);
      analyserRef.current = analyser;

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const updateMeters = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        const bars: number[] = [];
        const step = Math.floor(dataArray.length / 10);
        for (let i = 0; i < 10; i++) {
          const val = dataArray[i * step] || 0;
          bars.push(Math.max(12, Math.round((val / 255) * 100)));
        }
        setMicVolume(bars);
        animFrameRef.current = requestAnimationFrame(updateMeters);
      };
      updateMeters();

      const mimeTypes = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'];
      const supportedMime = mimeTypes.find((m) => MediaRecorder.isTypeSupported(m)) || '';

      const recorder = supportedMime ? new MediaRecorder(stream, { mimeType: supportedMime }) : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) {
          audioChunksRef.current.push(ev.data);
        }
      };

      recorder.onstop = () => {
        const mime = recorder.mimeType || 'audio/webm';
        const blob = new Blob(audioChunksRef.current, { type: mime });
        setRecBlob(blob);
        const url = URL.createObjectURL(blob);
        setRecUrl(url);
        setRecStatus('stopped');

        if (streamRef.current) {
          streamRef.current.getTracks().forEach((track) => track.stop());
        }
        if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      };

      recorder.start(250);
      setRecStatus('recording');
      setRecTime(0);

      timerIntervalRef.current = setInterval(() => {
        setRecTime((prev) => prev + 1);
      }, 1000);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Microphone access denied.';
      setError(`Could not access microphone: ${msg}. Please grant browser microphone permissions.`);
      setRecStatus('idle');
    }
  };

  const pauseRecording = () => {
    if (mediaRecorderRef.current && recStatus === 'recording') {
      mediaRecorderRef.current.pause();
      setRecStatus('paused');
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    }
  };

  const resumeRecording = () => {
    if (mediaRecorderRef.current && recStatus === 'paused') {
      mediaRecorderRef.current.resume();
      setRecStatus('recording');
      timerIntervalRef.current = setInterval(() => {
        setRecTime((prev) => prev + 1);
      }, 1000);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && (recStatus === 'recording' || recStatus === 'paused')) {
      mediaRecorderRef.current.stop();
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    }
  };

  const cancelRecording = () => {
    if (mediaRecorderRef.current && recStatus !== 'idle') {
      try {
        mediaRecorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
    }
    if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    if (recUrl) URL.revokeObjectURL(recUrl);

    setRecBlob(null);
    setRecUrl(null);
    setRecTime(0);
    setRecStatus('idle');
  };

  const handleUseRecording = async () => {
    if (!recBlob) return;
    const extension = recBlob.type.includes('mp4') ? 'mp4' : 'webm';
    const filename = `pw_teacher_narration_${Date.now()}.${extension}`;
    const file = new File([recBlob], filename, { type: recBlob.type });
    await handleAudioUpload(file);
  };

  const formatDuration = (secs: number): string => {
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  const formatSize = (bytes: number): string => {
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  // ── Already uploaded view ──────────────────────────────────────────────────
  if (uploadedFile) {
    return (
      <div className="card animate-fade-in border-[#EAECEF] bg-white">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-9 h-9 rounded-lg bg-[#F5F4FF] flex items-center justify-center text-[#5A4BDA] border border-[#D2CCFF]">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
              <path d="M9 18V5l12-2v13" />
              <circle cx="6" cy="18" r="3" />
              <circle cx="18" cy="16" r="3" />
            </svg>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-bold text-[#1A1A2E]">Teacher Narration</p>
            <p className="text-xs text-[#6B7280]">
              {duration ? formatDuration(duration) : 'Ready'}
              {' · '}
              {formatSize(uploadedFile.sizeBytes)}
              {uploadedFile.normalized && ' · FFmpeg Normalized'}
            </p>
          </div>
          <span className="badge-pw-teal ml-auto flex-shrink-0">✓ Ready</span>
        </div>

        {/* Audio player */}
        {uploadedFile.previewUrl && (
          <div className="mb-4 p-2.5 rounded-xl bg-[#F8F9FB] border border-[#EAECEF]">
            <audio
              ref={audioRef}
              src={uploadedFile.previewUrl}
              controls
              className="w-full h-10"
            />
          </div>
        )}

        {/* Decorative waveform */}
        <div className="flex items-center gap-1 h-7 mb-4 opacity-80 px-1">
          {Array.from({ length: 36 }, (_, i) => (
            <div
              key={i}
              className="flex-1 bg-gradient-to-t from-[#5A4BDA] to-[#7363FC] rounded-full"
              style={{ height: `${25 + Math.sin(i * 0.45) * 20 + ((i % 4) * 8)}%` }}
            />
          ))}
        </div>

        {/* File info and remove */}
        <div className="flex items-center justify-between text-xs text-[#6B7280] gap-2 flex-wrap">
          <div className="flex items-center gap-2 min-w-0">
            <span className="truncate max-w-[160px] font-medium text-[#1A1A2E]">{uploadedFile.filename}</span>
            {uploadedFile.detectedFormat && (
              <span className="badge-pw-royal text-[10px]">{uploadedFile.detectedFormat}</span>
            )}
          </div>
          <button
            onClick={() => {
              cancelRecording();
              setDuration(null);
              onRemove();
            }}
            disabled={disabled}
            className="btn-danger text-xs"
          >
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
              <polyline points="3 6 5 6 21 6" />
              <path d="M19 6l-1 14H6L5 6" />
            </svg>
            Remove / Replace
          </button>
        </div>
      </div>
    );
  }

  // ── Upload or Record Mode ──────────────────────────────────────────────────
  return (
    <div className={`space-y-0 ${disabled ? 'opacity-50 pointer-events-none' : ''}`}>

      {/* ── Mode A: Upload File (default view matching reference) ───────── */}
      {mode === 'upload' && (
        <div
          className={`upload-zone ${dragging ? 'upload-zone-active' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => !disabled && inputRef.current?.click()}
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT_ATTR}
            className="hidden"
            onChange={onInputChange}
            disabled={disabled}
          />

          {/* Music note icon in light purple circle */}
          <div
            className={`w-16 h-16 rounded-full flex items-center justify-center transition-all ${
              dragging ? 'bg-[#5A4BDA]/20 scale-110' : 'bg-[#F0EEFF]'
            }`}
          >
            <svg
              viewBox="0 0 24 24"
              width="28"
              height="28"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              className="w-7 h-7 text-[#5A4BDA]"
            >
              <path d="M9 18V5l12-2v13" />
              <circle cx="6" cy="18" r="3" />
              <circle cx="18" cy="16" r="3" />
            </svg>
          </div>

          {uploading ? (
            <div className="w-full space-y-2 text-center">
              <p className="text-sm text-[#5A4BDA] font-semibold">
                {processingStatus || `Uploading teacher audio... ${progress}%`}
              </p>
              <div className="progress-bar w-full max-w-xs mx-auto">
                <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
              </div>
            </div>
          ) : (
            <>
              <div className="text-center">
                <p className="font-semibold text-[#1A1A2E] text-[15px]">Upload Teacher Narration</p>
                <p className="text-xs text-[#9CA3AF] mt-1">Drag & drop or click to browse</p>
              </div>

              {/* Browse Files button */}
              <button
                type="button"
                className="btn-browse"
                onClick={(e) => {
                  e.stopPropagation();
                  inputRef.current?.click();
                }}
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
                Browse Files
              </button>

              <p className="text-[11px] text-[#9CA3AF]">
                Supports: MP3, WAV, M4A, MPEG &nbsp;•&nbsp; Max {MAX_MB}MB
              </p>
            </>
          )}
        </div>
      )}

      {/* ── Mode B: Direct Web Recording ──────────────────────────────────── */}
      {mode === 'record' && (
        <div className="p-6 rounded-2xl bg-[#FAFBFC] border-2 border-dashed border-[#D2CCFF] flex flex-col items-center justify-center gap-5 min-h-[220px]">
          {recStatus === 'idle' && (
            <div className="flex flex-col items-center gap-4 text-center">
              <button
                type="button"
                onClick={startRecording}
                disabled={disabled}
                className="w-16 h-16 rounded-full bg-gradient-to-br from-[#5A4BDA] to-[#7363FC] hover:from-[#4437B8] hover:to-[#5A4BDA] active:scale-95 transition-all text-white flex items-center justify-center shadow-lg shadow-[#5A4BDA]/30 group border-2 border-[#FBDE47]"
              >
                <div className="w-6 h-6 rounded-full bg-[#FBDE47] group-hover:scale-110 transition-transform shadow-sm" />
              </button>
              <div>
                <p className="font-semibold text-[#1A1A2E] text-[15px]">Click to Start Recording</p>
                <p className="text-xs text-[#9CA3AF] mt-1 max-w-xs">
                  Speak clearly into your microphone. Explain each step as you would on a PW smart board.
                </p>
              </div>
            </div>
          )}

          {(recStatus === 'recording' || recStatus === 'paused') && (
            <div className="w-full flex flex-col items-center gap-4">
              <div className="flex items-center gap-3">
                <span
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold ${
                    recStatus === 'recording'
                      ? 'bg-red-50 text-red-700 border border-red-200 animate-pulse'
                      : 'bg-[#FEF9C3] text-[#854D0E] border border-[#FBDE47]'
                  }`}
                >
                  <span className={`w-2 h-2 rounded-full ${recStatus === 'recording' ? 'bg-red-600' : 'bg-[#854D0E]'}`} />
                  {recStatus === 'recording' ? 'LIVE RECORDING' : 'PAUSED'}
                </span>
                <span className="font-mono text-2xl font-bold text-[#1A1A2E] tracking-wider">
                  {formatDuration(recTime)}
                </span>
              </div>

              <div className="flex items-center justify-center gap-1.5 h-12 w-full max-w-xs px-3 bg-white rounded-xl border border-[#EAECEF]">
                {micVolume.map((height, i) => (
                  <div
                    key={i}
                    className={`w-1.5 rounded-full transition-all duration-75 ${
                      recStatus === 'recording' ? 'bg-gradient-to-t from-[#5A4BDA] to-[#7363FC]' : 'bg-[#EAECEF]'
                    }`}
                    style={{ height: `${recStatus === 'recording' ? height : 15}%` }}
                  />
                ))}
              </div>

              <div className="flex items-center gap-3 mt-1">
                {recStatus === 'recording' ? (
                  <button type="button" onClick={pauseRecording} className="btn-secondary text-xs px-3 py-2">
                    Pause
                  </button>
                ) : (
                  <button type="button" onClick={resumeRecording} className="btn-secondary text-xs px-3 py-2 text-[#5A4BDA]">
                    Resume
                  </button>
                )}

                <button
                  type="button"
                  onClick={stopRecording}
                  className="bg-red-600 hover:bg-red-700 text-white font-semibold text-xs px-4 py-2 rounded-lg flex items-center gap-2 shadow-sm active:scale-95 transition-all"
                >
                  Stop Recording
                </button>

                <button
                  type="button"
                  onClick={cancelRecording}
                  className="text-xs text-[#6B7280] hover:text-[#1A1A2E] px-2 py-1"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {recStatus === 'stopped' && recUrl && (
            <div className="w-full space-y-4">
              <div className="flex items-center justify-between text-xs text-[#4B5563]">
                <span className="flex items-center gap-1.5 text-[#024148] font-semibold">
                  <span className="w-2 h-2 rounded-full bg-[#024148]" />
                  Recording Captured ({formatDuration(recTime)})
                </span>
                <span>Listen before submitting</span>
              </div>

              <div className="p-2 rounded-xl bg-white border border-[#EAECEF]">
                <audio src={recUrl} controls className="w-full h-9" />
              </div>

              {uploading ? (
                <div className="space-y-2 text-center py-2">
                  <p className="text-xs text-[#5A4BDA] font-medium">
                    {processingStatus || `Uploading your recording... ${progress}%`}
                  </p>
                  <div className="progress-bar w-full">
                    <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
                  </div>
                </div>
              ) : (
                <div className="flex items-center justify-between gap-3 pt-1">
                  <button type="button" onClick={cancelRecording} className="btn-secondary text-xs px-3 py-2">
                    ↺ Re-record
                  </button>
                  <button type="button" onClick={handleUseRecording} className="btn-accent-yellow text-xs px-5 py-2.5">
                    ✓ Use This Narration
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Mode switcher - small text link below the upload zone */}
      <div className="flex justify-center pt-3">
        {mode === 'upload' ? (
          <button
            type="button"
            onClick={() => { setMode('record'); setError(null); }}
            className="text-[11px] text-[#5A4BDA] hover:text-[#4437B8] font-medium transition-colors flex items-center gap-1.5"
          >
            <span className="w-2 h-2 rounded-full bg-[#FBDE47]" />
            Or record directly with your microphone
          </button>
        ) : (
          <button
            type="button"
            onClick={() => { setMode('upload'); setError(null); }}
            className="text-[11px] text-[#5A4BDA] hover:text-[#4437B8] font-medium transition-colors flex items-center gap-1.5"
          >
            <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="2" className="w-3 h-3">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            Or upload an audio file instead
          </button>
        )}
      </div>

      {/* Error message */}
      {error && (
        <div className="w-full p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs mt-3">
          {error}
        </div>
      )}
    </div>
  );
}

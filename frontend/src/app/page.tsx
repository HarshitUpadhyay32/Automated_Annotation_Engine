'use client';

import { useState, useCallback, useEffect } from 'react';
import { v4 as uuidv4 } from 'uuid';
import ImageUploader from '@/components/ImageUploader';
import AudioUploader from '@/components/AudioUploader';
import ProgressTracker from '@/components/ProgressTracker';
import TranscriptViewer from '@/components/TranscriptViewer';
import AnnotationPreview from '@/components/AnnotationPreview';
import Timeline from '@/components/Timeline';
import VideoPlayer from '@/components/VideoPlayer';
import type { AppSession, UploadedFile } from '@/types';
import {
  checkHealth,
  transcribeAudio,
  generateAnnotationPlan,
  generateTimeline,
  startVideoRender,
  getRenderStatus,
  loadSampleData,
} from '@/services/api';

// ── Initial session state ─────────────────────────────────────────────────────
const initialSession = (): AppSession => ({
  sessionId: uuidv4(),
  imageFileId: null,
  audioFileId: null,
  transcript: null,
  annotationPlan: null,
  stepPlan: null,
  validationReport: null,
  timeline: null,
  videoStatus: null,
  currentStage: 'idle',
  error: null,
});

export default function HomePage() {
  const [session, setSession] = useState<AppSession>(initialSession);
  const [imageFile, setImageFile] = useState<UploadedFile | null>(null);
  const [audioFile, setAudioFile] = useState<UploadedFile | null>(null);
  const [loadingSample, setLoadingSample] = useState(false);

  // Wake up Render free-tier backend on page load
  useEffect(() => {
    checkHealth().catch(() => {});
  }, []);

  const updateSession = useCallback((patch: Partial<AppSession>) => {
    setSession((prev) => ({ ...prev, ...patch }));
  }, []);

  // ── Handle uploads ──────────────────────────────────────────────────────────
  const handleImageUploaded = useCallback((file: UploadedFile) => {
    setImageFile(file);
    updateSession({ imageFileId: file.fileId, error: null });
  }, [updateSession]);

  const handleAudioUploaded = useCallback((file: UploadedFile) => {
    setAudioFile(file);
    updateSession({ audioFileId: file.fileId, error: null });
  }, [updateSession]);

  // ── Execute the Complete Pipeline (All Parts in One Flow) ───────────────────
  const runFullPipeline = useCallback(async (imgId: string, audId: string, sessId: string) => {
    updateSession({ error: null });

    try {
      // 1. Transcribe via Whisper
      updateSession({ currentStage: 'transcribing' });
      const currentTranscript = await transcribeAudio(audId, sessId);
      updateSession({ transcript: currentTranscript });

      // 2. Multimodal Gemini Understanding + Planner + SymPy Validation
      updateSession({ currentStage: 'understanding' });
      const { annotationPlan, stepPlan, validationReport } = await generateAnnotationPlan(sessId, imgId);
      updateSession({ annotationPlan, stepPlan, validationReport, currentStage: 'planning' });

      // 3. Audio & Annotation Timeline Synchronization
      updateSession({ currentStage: 'validating' });
      const timeline = await generateTimeline(sessId, audId);
      updateSession({ timeline });

      // 4. Render Video via FFmpeg
      updateSession({ currentStage: 'rendering' });
      const { videoId } = await startVideoRender(sessId, imgId, audId);

      // 5. Poll render progress
      const poll = setInterval(async () => {
        try {
          const status = await getRenderStatus(videoId);
          updateSession({ videoStatus: status });
          if (status.status === 'completed' || status.status === 'failed') {
            clearInterval(poll);
            updateSession({
              currentStage: status.status === 'completed' ? 'completed' : 'failed',
              error: status.error,
            });
            // Auto scroll to video once complete
            if (status.status === 'completed') {
              setTimeout(() => {
                const el = document.getElementById('video');
                if (el) el.scrollIntoView({ behavior: 'smooth' });
              }, 400);
            }
          }
        } catch {
          // ignore transient poll errors
        }
      }, 2000);

    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'An error occurred during pipeline processing.';
      updateSession({ currentStage: 'failed', error: message });
    }
  }, [updateSession]);

  // ── Triggered by main "Generate Video" button ───────────────────────────────
  const handleGenerate = useCallback(async () => {
    if (!session.imageFileId || !session.audioFileId) return;
    await runFullPipeline(session.imageFileId, session.audioFileId, session.sessionId);
  }, [session.imageFileId, session.audioFileId, session.sessionId, runFullPipeline]);

  // ── One-Click Sample Loader + Auto Run ──────────────────────────────────────
  const handleLoadSampleAndRun = async () => {
    setLoadingSample(true);
    updateSession({ error: null });

    try {
      const sample = await loadSampleData();
      const newSessionId = uuidv4();

      const img: UploadedFile = {
        fileId: sample.image.fileId,
        filename: sample.image.filename,
        fileType: sample.image.fileType,
        sizeBytes: sample.image.sizeBytes,
        previewUrl: sample.image.previewUrl,
      };

      const aud: UploadedFile = {
        fileId: sample.audio.fileId,
        filename: sample.audio.filename,
        fileType: sample.audio.fileType,
        sizeBytes: sample.audio.sizeBytes,
        previewUrl: undefined,
      };

      setImageFile(img);
      setAudioFile(aud);
      updateSession({
        sessionId: newSessionId,
        imageFileId: sample.image.fileId,
        audioFileId: sample.audio.fileId,
        transcript: null,
        annotationPlan: null,
        stepPlan: null,
        validationReport: null,
        timeline: null,
        videoStatus: null,
        currentStage: 'idle',
      });

      // Immediately run the pipeline with the sample
      await runFullPipeline(sample.image.fileId, sample.audio.fileId, newSessionId);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Failed to load sample data.';
      updateSession({ error: msg, currentStage: 'failed' });
    } finally {
      setLoadingSample(false);
    }
  };

  // ── Transcribe only ─────────────────────────────────────────────────────────
  const handleTranscribeOnly = async () => {
    if (!session.audioFileId) return;
    updateSession({ currentStage: 'transcribing', error: null });
    try {
      const t = await transcribeAudio(session.audioFileId, session.sessionId);
      updateSession({ transcript: t, currentStage: 'idle' });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Transcription failed.';
      updateSession({ currentStage: 'failed', error: message });
    }
  };

  // ── Reset ───────────────────────────────────────────────────────────────────
  const handleReset = () => {
    setImageFile(null);
    setAudioFile(null);
    setSession(initialSession());
  };

  const isProcessing =
    session.currentStage !== 'idle' &&
    session.currentStage !== 'completed' &&
    session.currentStage !== 'failed';

  const canGenerate = Boolean(session.imageFileId && session.audioFileId);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-10">

      {/* ── Hero section ──────────────────────────────────────────────────── */}
      <section className="text-center py-8 rounded-3xl bg-gradient-to-b from-[#F5F4FF]/80 via-[#FAFBFC] to-white">
        <h1 className="text-4xl sm:text-5xl lg:text-[3.5rem] font-extrabold tracking-tight text-[#1A1A2E] leading-tight">
          Automated Educational<br />
          <span className="text-[#5A4BDA]">Video</span> Studio
        </h1>

        <p className="max-w-xl mx-auto text-sm sm:text-base text-[#6B7280] leading-relaxed mt-4">
          Upload a question image and teacher audio, and let AI transcribe,
          annotate and render your video automatically.
        </p>
      </section>

      {/* ── Upload & Recording Section ────────────────────────────────────── */}
      <section id="upload" className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Question Image Card */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-full bg-[#5A4BDA] flex items-center justify-center">
                <span className="text-white text-xs font-bold">1</span>
              </div>
              <span className="font-semibold text-[#1A1A2E] text-[15px]">Question Image</span>
            </div>
          </div>
          <ImageUploader
            onUploaded={handleImageUploaded}
            onRemove={() => {
              setImageFile(null);
              updateSession({ imageFileId: null });
            }}
            uploadedFile={imageFile}
            disabled={isProcessing}
          />
        </div>

        {/* Teacher Narration Card */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-full bg-[#5A4BDA] flex items-center justify-center">
                <span className="text-white text-xs font-bold">2</span>
              </div>
              <span className="font-semibold text-[#1A1A2E] text-[15px]">Teacher Narration</span>
            </div>
            <span className="flex items-center gap-1 text-[11px] text-[#6B7280]">
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="2" className="text-[#6B7280]">
                <circle cx="12" cy="12" r="10" />
                <path d="M12 16v-4M12 8h.01" />
              </svg>
              All Audio Formats Supported
            </span>
          </div>
          <AudioUploader
            onUploaded={handleAudioUploaded}
            onRemove={() => {
              setAudioFile(null);
              updateSession({ audioFileId: null });
            }}
            uploadedFile={audioFile}
            disabled={isProcessing}
          />
        </div>
      </section>

      {/* ── Primary Action Controls ────────────────────────────────────────── */}
      <section className="flex flex-col items-center gap-4 py-2">
        {session.error && (
          <div className="w-full max-w-2xl p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm flex items-start gap-3">
            <span className="text-lg">⚠️</span>
            <div>
              <p className="font-bold">Execution Error</p>
              <p className="mt-0.5 text-red-600 text-xs">{session.error}</p>
            </div>
          </div>
        )}

        <div className="flex flex-wrap gap-3.5 justify-center items-center">
          {/* MAIN PIPELINE GENERATE BUTTON */}
          <button
            onClick={handleGenerate}
            disabled={!canGenerate || isProcessing}
            className="btn-primary text-base px-10 py-4 rounded-2xl"
          >
            {isProcessing ? (
              <>
                <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Generating Video...
              </>
            ) : (
              <>
                <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" className="w-4.5 h-4.5">
                  <polygon points="5 3 19 12 5 21 5 3" />
                </svg>
                Generate Full Educational Video
                <span className="ml-1">→</span>
              </>
            )}
          </button>

          {/* ONE CLICK SAMPLE */}
          <button
            onClick={handleLoadSampleAndRun}
            disabled={isProcessing || loadingSample}
            className="btn-accent-yellow text-sm px-5 py-3"
          >
            {loadingSample ? (
              <>
                <span className="w-4 h-4 border-2 border-slate-900/30 border-t-slate-900 rounded-full animate-spin" />
                Loading Sample...
              </>
            ) : (
              <>⚡ One-Click Demo</>
            )}
          </button>

          {/* TRANSCRIBE ONLY */}
          {session.audioFileId && !session.transcript && (
            <button
              onClick={handleTranscribeOnly}
              disabled={isProcessing}
              className="btn-secondary text-xs px-4 py-3"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5 text-[#5A4BDA]">
                <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                <line x1="12" y1="19" x2="12" y2="23" />
              </svg>
              Transcribe Only
            </button>
          )}

          {(session.currentStage === 'completed' || session.currentStage === 'failed') && (
            <button onClick={handleReset} className="btn-secondary text-xs px-4 py-3">
              ↺ Start New Video
            </button>
          )}
        </div>

        {!session.imageFileId && !session.audioFileId && (
          <p className="text-[#9CA3AF] text-xs">
            Upload files above or click <span className="text-[#5A4BDA] font-semibold">⚡ One-Click Demo</span> to test the full pipeline
          </p>
        )}
        {session.imageFileId && !session.audioFileId && (
          <p className="text-[#854D0E] text-xs bg-[#FEF9C3] px-3 py-1 rounded-full">⚠ Upload audio or record voice using the microphone tab</p>
        )}
        {!session.imageFileId && session.audioFileId && (
          <p className="text-[#854D0E] text-xs bg-[#FEF9C3] px-3 py-1 rounded-full">⚠ Please also upload a question image</p>
        )}
      </section>

      {/* ── Processing Status ─────────────────────────────────────────────── */}
      {session.currentStage !== 'idle' && (
        <section>
          <ProgressTracker currentStage={session.currentStage} error={session.error} />
        </section>
      )}

      {/* ── Transcript Viewer ─────────────────────────────────────────────── */}
      {session.transcript && (
        <section id="transcript">
          <TranscriptViewer
            transcript={session.transcript}
            sessionId={session.sessionId}
            onUpdate={(updated) => updateSession({ transcript: updated })}
          />
        </section>
      )}

      {/* ── Annotation Preview ────────────────────────────────────────────── */}
      {session.annotationPlan && imageFile && (
        <section id="preview">
          <AnnotationPreview
            imageUrl={imageFile.previewUrl || ''}
            annotationPlan={session.annotationPlan}
            stepPlan={session.stepPlan}
            validationReport={session.validationReport}
          />
        </section>
      )}

      {/* ── Audio-Synced Timeline ─────────────────────────────────────────── */}
      {session.timeline && session.stepPlan && (
        <section>
          <Timeline
            timeline={session.timeline}
            stepPlan={session.stepPlan}
          />
        </section>
      )}

      {/* ── Generated MP4 Video Player ────────────────────────────────────── */}
      {session.videoStatus && (
        <section id="video">
          <VideoPlayer videoStatus={session.videoStatus} />
        </section>
      )}

    </div>
  );
}

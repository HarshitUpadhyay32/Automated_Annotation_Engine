'use client';

import type { ProcessingStatus } from '@/types';
import { STAGE_LABELS } from '@/types';

interface Props {
  currentStage: ProcessingStatus;
  error: string | null;
}

const STAGES: { key: ProcessingStatus; icon: string; description: string }[] = [
  { key: 'uploading',    icon: '📤', description: 'Files loaded into Physics Wallah workspace' },
  { key: 'transcribing', icon: '🎧', description: 'Whisper AI transcribes teacher narration with micro-timestamps' },
  { key: 'understanding',icon: '🤖', description: 'Gemini 1.5 extracts diagram regions and mathematical equations' },
  { key: 'planning',     icon: '📋', description: 'Sequencing progressive step-by-step annotation actions' },
  { key: 'validating',   icon: '🧮', description: 'SymPy algebraic verification engine validates mathematical steps' },
  { key: 'rendering',    icon: '🎬', description: 'FFmpeg composites dynamic SVG annotations & renders synchronized MP4' },
  { key: 'completed',    icon: '✅', description: 'Physics Wallah educational video ready for preview & download' },
];

const ORDER: ProcessingStatus[] = [
  'uploading', 'transcribing', 'understanding', 'planning', 'validating', 'rendering', 'completed',
];

function getStageIndex(stage: ProcessingStatus): number {
  return ORDER.indexOf(stage);
}

export default function ProgressTracker({ currentStage, error }: Props) {
  const currentIndex = getStageIndex(currentStage);
  const isFailed = currentStage === 'failed';

  return (
    <div className="card animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <h2 className="section-title">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5 text-[#5A4BDA]">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
          </svg>
          <span>Pipeline Execution Status</span>
        </h2>
        {!isFailed && currentStage !== 'completed' && (
          <span className="flex items-center gap-2 text-sm text-[#5A4BDA] font-semibold">
            <span className="w-2.5 h-2.5 rounded-full bg-[#5A4BDA] animate-ping" />
            {STAGE_LABELS[currentStage]}
          </span>
        )}
        {currentStage === 'completed' && (
          <span className="badge-pw-teal font-bold">✓ 100% Pipeline Complete</span>
        )}
        {isFailed && (
          <span className="badge-red">Pipeline Failed</span>
        )}
      </div>

      {/* Stage steps */}
      <div className="space-y-2.5">
        {STAGES.map((stage) => {
          const stageIdx = getStageIndex(stage.key);
          const isActive = currentStage === stage.key;
          const isComplete = !isFailed && stageIdx < currentIndex;
          const isCurrent = isActive;

          let containerClass = 'stage-pending';
          if (isCurrent && !isFailed) containerClass = 'stage-active';
          else if (isComplete) containerClass = 'stage-complete';
          else if (isFailed && stageIdx === currentIndex) containerClass = 'stage-error';

          return (
            <div key={stage.key} className={containerClass}>
              {/* Icon */}
              <div className={`w-9 h-9 rounded-xl flex items-center justify-center text-sm flex-shrink-0 font-bold transition-all ${
                isComplete    ? 'bg-[#024148] text-white' :
                isCurrent     ? 'bg-[#5A4BDA] text-white shadow-sm shadow-[#5A4BDA]/30' :
                isFailed && stageIdx === currentIndex ? 'bg-red-100 text-red-700 border border-red-200' :
                'bg-[#EAECEF] text-[#6B7280]'
              }`}>
                {isComplete ? '✓' : isFailed && stageIdx === currentIndex ? '✗' : stage.icon}
              </div>

              {/* Text */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <p className={`text-sm font-semibold ${
                    isComplete    ? 'text-[#024148]' :
                    isCurrent     ? 'text-[#111827]' :
                    isFailed && stageIdx === currentIndex ? 'text-red-800' :
                    'text-[#6B7280]'
                  }`}>
                    {STAGE_LABELS[stage.key]}
                  </p>
                  {isCurrent && (
                    <span className="badge-pw-yellow text-[10px] py-0 px-2 animate-pulse">
                      In Progress
                    </span>
                  )}
                </div>
                {(isComplete || isCurrent) && (
                  <p className="text-xs text-[#4B5563] mt-0.5">{stage.description}</p>
                )}
              </div>

              {/* Spinner / check */}
              {isCurrent && !isFailed && (
                <span className="w-4 h-4 border-2 border-[#5A4BDA]/25 border-t-[#5A4BDA] rounded-full animate-spin flex-shrink-0" />
              )}
              {isComplete && (
                <span className="text-[#024148] font-bold text-sm flex-shrink-0">✓</span>
              )}
            </div>
          );
        })}
      </div>

      {/* Error detail */}
      {isFailed && error && (
        <div className="mt-4 p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm">
          <p className="font-semibold mb-1 text-red-900">Error at stage: {STAGE_LABELS[currentStage]}</p>
          <p className="text-red-700 text-xs">{error}</p>
        </div>
      )}
    </div>
  );
}

'use client';

import { useState } from 'react';
import type { Timeline as TimelineType, StepPlan } from '@/types';

interface Props {
  timeline: TimelineType;
  stepPlan: StepPlan;
}

function formatTime(s: number): string {
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, '0')}`;
}

export default function Timeline({ timeline, stepPlan }: Props) {
  const [hoveredStep, setHoveredStep] = useState<number | null>(null);
  const duration = timeline.totalDuration;

  // PW Colors for steps
  const pwStepColors = ['#5A4BDA', '#7363FC', '#FBDE47', '#024148', '#4437B8', '#D2CCFF'];
  const darkTextColors = new Set(['#FBDE47', '#D2CCFF']);

  return (
    <div className="card animate-fade-in space-y-5">
      {/* Header */}
      <div>
        <h2 className="section-title">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5 text-[#5A4BDA]">
            <line x1="8" y1="6" x2="21" y2="6" />
            <line x1="8" y1="12" x2="21" y2="12" />
            <line x1="8" y1="18" x2="21" y2="18" />
            <line x1="3" y1="6" x2="3.01" y2="6" />
            <line x1="3" y1="12" x2="3.01" y2="12" />
            <line x1="3" y1="18" x2="3.01" y2="18" />
          </svg>
          <span>Narration &amp; Annotation Audio Sync Timeline</span>
        </h2>
        <p className="text-xs text-[#4B5563] mt-0.5">
          {stepPlan.totalSteps} synchronized pedagogical steps · {formatTime(duration)} total video length
        </p>
      </div>

      {/* Visual timeline bar */}
      <div className="relative">
        <div className="h-8 bg-[#EAECEF] rounded-xl overflow-hidden border border-[#E2E5EB] relative">
          {stepPlan.steps.map((step, idx) => {
            const left = ((step.start / duration) * 100).toFixed(2);
            const width = (((step.end - step.start) / duration) * 100).toFixed(2);
            const color = pwStepColors[idx % pwStepColors.length];

            return (
              <div
                key={step.step}
                className="absolute top-0 bottom-0 opacity-90 hover:opacity-100 cursor-pointer transition-all rounded-sm border-r border-white"
                style={{
                  left: `${left}%`,
                  width: `${width}%`,
                  backgroundColor: color,
                  boxShadow: hoveredStep === idx ? '0 0 10px rgba(90, 75, 218, 0.45)' : undefined,
                  outline: hoveredStep === idx ? '2px solid #111827' : undefined,
                }}
                onMouseEnter={() => setHoveredStep(idx)}
                onMouseLeave={() => setHoveredStep(null)}
              />
            );
          })}
        </div>

        {/* Time markers */}
        <div className="flex justify-between text-[10px] text-[#6B7280] mt-1.5 font-mono">
          <span>0:00</span>
          <span>{formatTime(duration / 4)}</span>
          <span>{formatTime(duration / 2)}</span>
          <span>{formatTime((duration * 3) / 4)}</span>
          <span className="text-[#5A4BDA] font-semibold">{formatTime(duration)}</span>
        </div>
      </div>

      {/* Step list */}
      <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
        {stepPlan.steps.map((step, idx) => {
          const color = pwStepColors[idx % pwStepColors.length];
          const useDarkText = darkTextColors.has(color);
          return (
            <div
              key={step.step}
              className={`flex items-start gap-3 p-3 rounded-xl border transition-all cursor-default ${
                hoveredStep === idx
                  ? 'border-[#5A4BDA] bg-[#F5F4FF]'
                  : 'border-[#EAECEF] bg-[#F8F9FB] hover:bg-[#F5F4FF]/50'
              }`}
              onMouseEnter={() => setHoveredStep(idx)}
              onMouseLeave={() => setHoveredStep(null)}
            >
              {/* Step number */}
              <div
                className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold flex-shrink-0 shadow-sm ${
                  useDarkText ? 'text-[#111827]' : 'text-white'
                }`}
                style={{ backgroundColor: color }}
              >
                {step.step}
              </div>

              {/* Content */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <span className="text-xs font-mono text-[#5A4BDA] font-semibold">
                    {formatTime(step.start)} → {formatTime(step.end)}
                  </span>
                  <span className="badge-pw-royal capitalize text-[10px]">{step.action.replace('_', ' ')}</span>
                  {step.inferred && <span className="badge-pw-yellow text-[10px]">inferred</span>}
                </div>
                <p className="text-sm font-mono text-[#111827] truncate font-medium">{step.content}</p>
                <p className="text-xs text-[#4B5563] mt-0.5">{step.explanation}</p>
                {step.ruleUsed && (
                  <p className="text-[11px] text-[#5A4BDA] font-medium mt-0.5">PW Rule: {step.ruleUsed}</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

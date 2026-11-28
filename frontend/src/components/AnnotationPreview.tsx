'use client';

import type { AnnotationPlan, StepPlan, ValidationReport } from '@/types';

interface Props {
  imageUrl: string;
  annotationPlan: AnnotationPlan;
  stepPlan: StepPlan | null;
  validationReport: ValidationReport | null;
}

const TYPE_COLORS: Record<string, string> = {
  equation:    '#7363FC', // PW Bright Violet
  highlight:   '#FBDE47', // PW Bright Yellow
  underline:   '#FBDE47',
  arrow:       '#FBDE47',
  label:       '#5A4BDA', // PW Royal Blue
  diagram:     '#4437B8', // PW Deep Blue
  handwriting: '#111827', // PW Deep Charcoal
  shape:       '#FBDE47',
};

export default function AnnotationPreview({
  imageUrl,
  annotationPlan,
  stepPlan,
  validationReport,
}: Props) {
  return (
    <div className="card animate-fade-in space-y-6">
      {/* Header */}
      <div>
        <h2 className="section-title">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5 text-[#5A4BDA]">
            <circle cx="12" cy="12" r="10" />
            <line x1="2" y1="12" x2="22" y2="12" />
            <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
          </svg>
          <span>Gemini &amp; SymPy Annotation Plan</span>
        </h2>
        <p className="text-xs text-[#4B5563] mt-0.5">
          {annotationPlan.annotations?.length ?? 0} sequenced progressive annotations ·{' '}
          Subject: <span className="text-[#5A4BDA] font-semibold">{annotationPlan.imageUnderstanding?.topic || 'General'}</span>
        </p>
      </div>

      {/* Metrics summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Problem Type', value: annotationPlan.imageUnderstanding?.problemType || 'Math / Concept', icon: '🎯' },
          { label: 'Expressions', value: `${annotationPlan.imageUnderstanding?.expressions?.length ?? 0} equations`, icon: '∑' },
          { label: 'Annotations', value: `${annotationPlan.annotations?.length ?? 0} keyframes`, icon: '✏️' },
          { label: 'SymPy Math Valid', value: validationReport?.overallValid ? '100% Verified ✓' : 'Review Needed', icon: '🧮' },
        ].map((item) => (
          <div key={item.label} className="bg-[#F8F9FB] rounded-xl p-3.5 border border-[#EAECEF]">
            <p className="text-lg mb-1">{item.icon}</p>
            <p className="text-xs text-[#6B7280]">{item.label}</p>
            <p className="text-sm font-bold text-[#111827] mt-0.5">{item.value}</p>
          </div>
        ))}
      </div>

      {/* Annotation list by type */}
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <p className="text-sm font-semibold text-[#111827]">Progressive Mathematical Sequence</p>
          <span className="badge-pw-royal text-xs">Physics Wallah Palette Applied</span>
        </div>
        <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
          {annotationPlan.annotations.map((ann) => (
            <div key={ann.annotationId} className="flex items-start gap-3 p-3 rounded-xl bg-[#F8F9FB] border border-[#EAECEF] hover:border-[#D2CCFF] hover:bg-[#F5F4FF]/40 transition-colors">
              {/* Type badge */}
              <span
                className="mt-1.5 w-2.5 h-2.5 rounded-full flex-shrink-0 ring-1 ring-black/10"
                style={{ backgroundColor: TYPE_COLORS[ann.type] || '#5A4BDA' }}
              />
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-mono text-[#5A4BDA] font-semibold">{ann.start.toFixed(1)}s–{ann.end.toFixed(1)}s</span>
                  <span className="badge-pw-royal capitalize text-[10px]">{ann.type}</span>
                  {ann.inferred && <span className="badge-pw-yellow text-[10px]">inferred</span>}
                  {ann.dependsOn && <span className="text-[10px] text-[#6B7280]">↳ depends on: {ann.dependsOn}</span>}
                </div>
                <p className="text-sm text-[#111827] mt-1 font-mono font-medium break-words">{ann.content}</p>
                <p className="text-xs text-[#4B5563] mt-0.5">{ann.explanation}</p>
              </div>

              {/* Validation status */}
              {validationReport && (
                (() => {
                  const stepIdx = annotationPlan.annotations.indexOf(ann) + 1;
                  const v = validationReport.validations.find((x) => x.step === stepIdx);
                  if (!v) return null;
                  return (
                    <span className={`text-xs font-bold flex-shrink-0 px-2.5 py-0.5 rounded-full ${
                      v.status === 'valid' ? 'bg-[#E6F4F1] text-[#024148] border border-[#99D5C9]' :
                      v.status === 'invalid' ? 'bg-red-50 text-red-700 border border-red-200' :
                      'bg-[#EAECEF] text-[#4B5563] border border-[#E2E5EB]'
                    }`}>
                      {v.status === 'valid' ? 'SymPy Valid ✓' : v.status === 'invalid' ? 'Invalid ✗' : 'Review'}
                    </span>
                  );
                })()
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Flags */}
      {annotationPlan.flags.length > 0 && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
          <p className="text-xs font-bold text-amber-800 mb-1">⚠ Flags for review:</p>
          <ul className="space-y-0.5">
            {annotationPlan.flags.map((flag, i) => (
              <li key={i} className="text-xs text-amber-800">• {flag}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

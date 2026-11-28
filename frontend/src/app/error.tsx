'use client';

import { useEffect } from 'react';

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error('Application error:', error);
  }, [error]);

  return (
    <div className="min-h-[60vh] flex items-center justify-center px-4">
      <div className="max-w-md w-full card text-center space-y-4">
        <div className="w-12 h-12 rounded-full bg-red-50 border border-red-200 flex items-center justify-center mx-auto text-red-600 text-xl">
          ⚠
        </div>
        <h2 className="text-lg font-bold text-[#1A1A2E]">Something went wrong</h2>
        <p className="text-xs text-[#6B7280] break-words">
          {error.message || 'An unexpected client-side error occurred. If the app was just updated, please reload the page.'}
        </p>
        <div className="flex items-center justify-center gap-3 pt-2">
          <button
            onClick={() => window.location.reload()}
            className="btn-primary text-xs px-4 py-2.5"
          >
            Reload Page
          </button>
          <button
            onClick={() => reset()}
            className="btn-secondary text-xs px-4 py-2.5"
          >
            Try Again
          </button>
        </div>
      </div>
    </div>
  );
}

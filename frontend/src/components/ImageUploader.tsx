'use client';

import { useState, useCallback, useRef, DragEvent } from 'react';
import { uploadImage, selectFilePage } from '@/services/api';
import type { UploadedFile } from '@/types';

interface Props {
  onUploaded: (file: UploadedFile) => void;
  onRemove: () => void;
  uploadedFile: UploadedFile | null;
  disabled?: boolean;
}

const ACCEPTED_EXTENSIONS = new Set([
  '.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tiff', '.tif', '.svg', '.heic', '.heif', '.avif',
  '.pdf', '.doc', '.docx',
  '.ppt', '.pptx', '.odp',
]);

const ACCEPT_ATTR = [
  'image/*',
  '.png,.jpg,.jpeg,.webp,.gif,.bmp,.tiff,.tif,.svg,.heic,.heif,.avif',
  '.pdf,.doc,.docx',
  '.ppt,.pptx,.odp',
  'application/pdf',
  'application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'application/vnd.ms-powerpoint',
  'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  'application/vnd.oasis.opendocument.presentation',
].join(',');

const MAX_MB = 50;

export default function ImageUploader({ onUploaded, onRemove, uploadedFile, disabled }: Props) {
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [processingStatus, setProcessingStatus] = useState<string>('');
  const [progress, setProgress] = useState(0);
  const [selectingPage, setSelectingPage] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [queuedFiles, setQueuedFiles] = useState<UploadedFile[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  const getExt = (name: string) => {
    const idx = name.lastIndexOf('.');
    return idx >= 0 ? name.slice(idx).toLowerCase() : '';
  };

  const validateFile = (file: File): string | null => {
    const ext = getExt(file.name);
    if (!ACCEPTED_EXTENSIONS.has(ext) && !file.type.startsWith('image/')) {
      return `Unsupported format "${ext || file.type}". Allowed: PNG, JPG, WEBP, GIF, BMP, TIFF, SVG, HEIC, AVIF, PDF, DOC, DOCX, PPT, PPTX, ODP.`;
    }
    if (file.size === 0) {
      return 'Selected file is empty (0 bytes).';
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      return `File is too large (${(file.size / 1024 / 1024).toFixed(1)} MB). Maximum: ${MAX_MB} MB.`;
    }
    return null;
  };

  const handleFiles = useCallback(async (files: FileList | File[]) => {
    setError(null);
    const fileArr = Array.from(files);
    if (fileArr.length === 0) return;

    for (const file of fileArr) {
      const err = validateFile(file);
      if (err) {
        setError(err);
        return;
      }
    }

    setUploading(true);
    setProgress(0);
    setProcessingStatus('Uploading & validating signature...');

    try {
      const uploadedResults: UploadedFile[] = [];
      for (let i = 0; i < fileArr.length; i++) {
        const file = fileArr[i];
        setProcessingStatus(
          fileArr.length > 1
            ? `Processing file ${i + 1}/${fileArr.length}: ${file.name}...`
            : `Converting & extracting pages...`
        );
        const result = await uploadImage(file, (pct) => {
          setProgress(pct);
          if (pct >= 100) {
            setProcessingStatus('Converting document/image on server...');
          }
        });
        uploadedResults.push(result);
      }

      setQueuedFiles((prev) => [...prev, ...uploadedResults]);
      onUploaded(uploadedResults[0]);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Upload or conversion failed.');
    } finally {
      setUploading(false);
      setProcessingStatus('');
    }
  }, [onUploaded]);

  const handleSelectPage = async (pageNumber: number) => {
    if (!uploadedFile || disabled) return;
    setSelectingPage(pageNumber);
    setError(null);
    try {
      const res = await selectFilePage(uploadedFile.fileId, pageNumber);
      const updated: UploadedFile = {
        ...uploadedFile,
        selectedPage: res.selectedPage,
        previewUrl: `${res.previewUrl}&t=${Date.now()}`,
      };
      setQueuedFiles((prev) =>
        prev.map((f) => (f.fileId === updated.fileId ? updated : f))
      );
      onUploaded(updated);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to switch page.');
    } finally {
      setSelectingPage(null);
    }
  };

  const onDrop = useCallback((e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFiles(e.dataTransfer.files);
    }
  }, [handleFiles]);

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFiles(e.target.files);
    }
    e.target.value = '';
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  if (uploadedFile) {
    const hasMultiplePages = (uploadedFile.totalPages ?? 1) > 1 && uploadedFile.pages && uploadedFile.pages.length > 1;

    return (
      <div className="card animate-fade-in border-[#EAECEF] bg-white">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-9 h-9 rounded-lg bg-[#F5F4FF] flex items-center justify-center text-[#5A4BDA] border border-[#D2CCFF]">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <path d="M3 9h18M9 21V9" />
            </svg>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-bold text-[#1A1A2E]">Question Visual / Document</p>
            <p className="text-xs text-[#6B7280] truncate">
              {uploadedFile.detectedFormat || 'Image'}
              {uploadedFile.totalPages && uploadedFile.totalPages > 1
                ? ` · Page ${uploadedFile.selectedPage || 1} of ${uploadedFile.totalPages}`
                : ' · Ready for Gemini'}
            </p>
          </div>
          <span className="badge-pw-teal ml-auto flex-shrink-0">✓ Ready</span>
        </div>

        {/* Multi-file switcher if user uploaded multiple files */}
        {queuedFiles.length > 1 && (
          <div className="mb-3 flex flex-wrap gap-1.5">
            {queuedFiles.map((qf) => (
              <button
                key={qf.fileId}
                type="button"
                onClick={() => onUploaded(qf)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-all truncate max-w-[160px] ${
                  qf.fileId === uploadedFile.fileId
                    ? 'bg-[#5A4BDA] text-white border-[#5A4BDA]'
                    : 'bg-[#F8F9FB] text-[#4B5563] border-[#EAECEF] hover:border-[#5A4BDA]/50'
                }`}
                title={qf.filename}
              >
                {qf.filename}
              </button>
            ))}
          </div>
        )}

        {/* Active Preview */}
        {uploadedFile.previewUrl && (
          <div className="rounded-xl overflow-hidden mb-4 border border-[#EAECEF] bg-[#F8F9FB]">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={uploadedFile.previewUrl}
              alt="Question preview"
              className="w-full object-contain max-h-56"
            />
          </div>
        )}

        {/* Page / Slide selector for PDF, DOCX, PPTX, ODP */}
        {hasMultiplePages && (
          <div className="mb-4 p-3 rounded-xl bg-[#F8F9FB] border border-[#EAECEF]">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-[#1A1A2E]">
                Select Page / Slide ({uploadedFile.totalPages} extracted)
              </span>
              {selectingPage !== null && (
                <span className="text-[11px] text-[#5A4BDA] font-medium">Switching to page {selectingPage}...</span>
              )}
            </div>
            <div className="flex gap-2 overflow-x-auto pb-1">
              {uploadedFile.pages!.map((p) => {
                const isSelected = (uploadedFile.selectedPage || 1) === p.page_number;
                return (
                  <button
                    key={p.page_number}
                    type="button"
                    disabled={disabled || selectingPage !== null}
                    onClick={() => handleSelectPage(p.page_number)}
                    className={`flex-shrink-0 rounded-lg overflow-hidden border-2 transition-all text-left ${
                      isSelected
                        ? 'border-[#5A4BDA] ring-2 ring-[#5A4BDA]/20 bg-white'
                        : 'border-[#EAECEF] hover:border-[#7363FC] bg-white opacity-80 hover:opacity-100'
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={p.preview_url}
                      alt={`Page ${p.page_number}`}
                      className="w-20 h-14 object-cover bg-white"
                    />
                    <div className={`text-[10px] font-semibold text-center py-0.5 ${
                      isSelected ? 'bg-[#5A4BDA] text-white' : 'bg-[#F8F9FB] text-[#4B5563]'
                    }`}>
                      Page {p.page_number}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {error && (
          <div className="mb-3 p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
            {error}
          </div>
        )}

        {/* File info & actions */}
        <div className="flex items-center justify-between text-xs text-[#6B7280] gap-2 flex-wrap">
          <div className="flex items-center gap-2 min-w-0">
            <span className="truncate max-w-[160px] font-medium text-[#1A1A2E]">{uploadedFile.filename}</span>
            {uploadedFile.detectedFormat && (
              <span className="badge-pw-royal text-[10px]">{uploadedFile.detectedFormat}</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <span className="badge-slate">{formatSize(uploadedFile.sizeBytes)}</span>
            <button
              onClick={() => {
                setQueuedFiles([]);
                onRemove();
              }}
              disabled={disabled}
              className="btn-danger text-xs"
            >
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" className="w-3.5 h-3.5">
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6l-1 14H6L5 6" />
                <path d="M10 11v6M14 11v6" />
              </svg>
              Remove
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div
      className={`upload-zone ${dragging ? 'upload-zone-active' : ''} ${disabled ? 'opacity-50 pointer-events-none' : ''}`}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      onClick={() => !disabled && inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={ACCEPT_ATTR}
        className="hidden"
        onChange={onInputChange}
        disabled={disabled}
      />

      {/* Icon in light purple circle */}
      <div className={`w-16 h-16 rounded-full flex items-center justify-center transition-all ${
        dragging ? 'bg-[#5A4BDA]/20 scale-110' : 'bg-[#F0EEFF]'
      }`}>
        <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="1.5" className="w-7 h-7 text-[#5A4BDA]">
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <circle cx="8.5" cy="8.5" r="1.5" />
          <polyline points="21 15 16 10 5 21" />
        </svg>
      </div>

      {uploading ? (
        <div className="w-full space-y-2 text-center">
          <p className="text-sm text-[#5A4BDA] font-semibold">
            {processingStatus || `Uploading... ${progress}%`}
          </p>
          <div className="progress-bar w-full max-w-xs mx-auto">
            <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      ) : (
        <>
          <div className="text-center">
            <p className="font-semibold text-[#1A1A2E] text-[15px]">Upload Question, Document or Slides</p>
            <p className="text-xs text-[#9CA3AF] mt-1">
              Drag & drop or click to browse
            </p>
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
            Supports: PNG, JPG, WEBP &nbsp;•&nbsp; Max {MAX_MB}MB
          </p>
        </>
      )}

      {error && (
        <div className="w-full p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs text-center">
          {error}
        </div>
      )}
    </div>
  );
}

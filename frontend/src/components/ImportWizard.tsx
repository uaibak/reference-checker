import { useRef, useState } from 'react'
import { AlertTriangle, ArrowLeft, ArrowRight, CircleStop, FileUp, LoaderCircle, Play, UploadCloud } from 'lucide-react'
import type { ConfigStatus, PreviewResult, SourceInfo } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  text: string
  setText: (value: string) => void
  step: number
  onStepChange: (step: number) => void
  sources: string[]
  availableSources: SourceInfo[]
  onToggleSource: (source: string) => void
  preview: PreviewResult | null
  onPreview: () => Promise<boolean>
  onImportText: () => Promise<boolean>
  onImportFile: (file: File) => void
  onStart: () => void
  onCancel: () => void
  running: boolean
  importedCount: number
  config: ConfigStatus | null
}

const steps = ['Paste or upload', 'Check parsed fields', 'Run verification']

export default function ImportWizard({
  text,
  setText,
  step,
  onStepChange,
  sources,
  availableSources,
  onToggleSource,
  preview,
  onPreview,
  onImportText,
  onImportFile,
  onStart,
  onCancel,
  running,
  importedCount,
  config,
}: Props) {
  const [dragging, setDragging] = useState(false)
  const [checking, setChecking] = useState(false)
  const [importing, setImporting] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const handleFile = (file?: File) => {
    if (file) onImportFile(file)
    if (fileRef.current) fileRef.current.value = ''
  }

  const duplicateIndexes = new Set((preview?.duplicates ?? []).map((item) => item.index))

  const handlePreviewClick = async () => {
    setChecking(true)
    try {
      if (await onPreview()) onStepChange(1)
    } finally {
      setChecking(false)
    }
  }

  const handleConfirmImport = async () => {
    setImporting(true)
    try {
      if (await onImportText()) onStepChange(2)
    } finally {
      setImporting(false)
    }
  }

  const sourceHint = (source: SourceInfo) => {
    if (!source.configured) return 'Not configured — unavailable in live mode'
    if (source.key === 'wsc') return `Mode: ${config?.wsc_adapter ?? 'live'}`
    if (source.key === 'scholar') {
      if (config?.scholar_provider === 'none') return 'Provider unavailable'
      return config?.scholar_key_configured
        ? `Ready via ${config.scholar_provider}`
        : `Provider ${config?.scholar_provider ?? 'unknown'} needs a key`
    }
    return `Adapter: ${source.adapter_type}`
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">New verification</h1>
        <p className="mt-1 text-sm text-subtle">
          Three short steps. Original citations are preserved exactly.
        </p>
      </div>

      <div className="card p-5">
        <ol className="flex flex-wrap items-center gap-3 text-sm">
          {steps.map((label, index) => (
            <li key={label} className="flex items-center gap-3">
              <span
                className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold ${
                  index <= step ? 'bg-brand-600 text-white' : 'bg-slate-100 text-subtle'
                }`}
              >
                {index + 1}
              </span>
              <span className={index === step ? 'font-semibold text-ink' : 'text-subtle'}>{label}</span>
              {index < steps.length - 1 && <span className="mx-1 h-px w-8 bg-line" />}
            </li>
          ))}
        </ol>
      </div>

      {step === 0 && (
        <div className="card p-6">
          <label className="text-sm font-semibold text-slate-800" htmlFor="bibliography">
            Bibliography text
          </label>
          <p className="mt-1 text-xs text-subtle">
            APA, MLA, Chicago, Vancouver, IEEE, GB/T 7714, BibTeX, RIS, arXiv and plain citations are supported. TXT, DOCX, PDF, XLSX and CSV can also be uploaded.
          </p>
          <textarea
            id="bibliography"
            className="input mt-4 min-h-[340px] resize-y font-serif leading-relaxed"
            placeholder={'[1] Author A, Author B. Publication title[J]. Journal, 2025, 12(1): 1-10.'}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="mt-4 flex flex-wrap gap-3">
            <button
              className="btn-primary"
              onClick={() => void handlePreviewClick()}
              disabled={!text.trim() || running || checking}
            >
              {checking ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
              {checking ? 'Checking…' : 'Check parsed fields'}
            </button>
            <button className="btn-secondary" onClick={() => fileRef.current?.click()} disabled={running}>
              <FileUp className="h-4 w-4" /> Upload file
            </button>
            <input
              ref={fileRef}
              type="file"
              className="hidden"
              accept=".txt,.csv,.xlsx,.docx,.pdf"
              onChange={(event) => handleFile(event.target.files?.[0])}
            />
          </div>
          <div
            className={`mt-4 rounded-lg border border-dashed p-4 text-center text-xs transition ${dragging ? 'border-indigo-400 bg-indigo-50' : 'border-line text-slate-400'}`}
            onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => { event.preventDefault(); setDragging(false); handleFile(event.dataTransfer.files?.[0]) }}
          >
            <UploadCloud className="mx-auto mb-1 h-5 w-5" /> Drop a bibliography file here
          </div>
        </div>
      )}

      {step === 1 && (
        <div className="card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-5">
            <div>
              <h2 className="text-sm font-semibold text-ink">Parsed preview</h2>
              <p className="mt-1 text-xs text-subtle">
                {preview?.count ?? 0} references found. Fields marked for review are not invented.
              </p>
            </div>
            <button className="btn-secondary" onClick={() => onStepChange(0)}>
              <ArrowLeft className="h-4 w-4" /> Edit text
            </button>
          </div>
          {(preview?.duplicates.length ?? 0) > 0 && (
            <div className="mx-5 mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                {preview?.duplicates.length} duplicate reference{preview?.duplicates.length === 1 ? '' : 's'} detected.
                They will be skipped on import and will not be verified again.
              </span>
            </div>
          )}
          <div className="max-h-[420px] overflow-y-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-canvas text-xs uppercase tracking-wide text-subtle">
                <tr>
                  <th className="px-4 py-3">No.</th>
                  <th className="px-4 py-3">Title</th>
                  <th className="px-4 py-3">Author</th>
                  <th className="px-4 py-3">Year</th>
                  <th className="px-4 py-3">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(preview?.references ?? []).map((ref, index) => (
                  <tr key={index} className="hover:bg-canvas">
                    <td className="px-4 py-3 text-xs text-subtle">{ref.reference_number ?? index + 1}</td>
                    <td className="max-w-md px-4 py-3 text-xs text-slate-800">{ref.title ?? '—'}</td>
                    <td className="px-4 py-3 text-xs text-muted">{ref.first_author ?? '—'}</td>
                    <td className="px-4 py-3 text-xs tabular-nums text-muted">{ref.year ?? '—'}</td>
                    <td className="px-4 py-3">
                      {duplicateIndexes.has(index) ? (
                        <StatusBadge status="UNCERTAIN" compact />
                      ) : ref.needs_review ? (
                        <StatusBadge status="MANUAL REVIEW" compact />
                      ) : (
                        <StatusBadge status="COMPLETED" compact />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex justify-end gap-3 border-t border-line p-5">
            <button
              className="btn-primary"
              onClick={() => void handleConfirmImport()}
              disabled={!preview?.count || running || importing}
            >
              {importing ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
              {importing ? 'Importing…' : 'Confirm import'}
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card p-6">
            <h2 className="text-sm font-semibold text-ink">Choose sources</h2>
            <p className="mt-1 text-xs text-subtle">Sources run independently. A failure in one does not block the other.</p>
            <div className="mt-4 space-y-3">
              {availableSources.map((source) => (
                <label
                  key={source.key}
                  className={`flex items-start gap-3 rounded-lg border p-3 ${
                    source.configured ? 'cursor-pointer border-line hover:bg-canvas' : 'cursor-not-allowed border-slate-100 bg-canvas opacity-60'
                  }`}
                >
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                    checked={sources.includes(source.key)}
                    disabled={!source.configured}
                    onChange={() => onToggleSource(source.key)}
                  />
                  <span>
                    <span className="block text-sm font-medium text-slate-800">{source.label}</span>
                    <span className="block text-xs text-subtle">{source.description}</span>
                    <span className="mt-0.5 block text-[11px] text-slate-400">{sourceHint(source)}</span>
                  </span>
                </label>
              ))}
              {!availableSources.length && (
                <div className="rounded-lg border border-dashed border-line p-4 text-center">
                  <p className="text-sm font-medium text-ink">No sources are registered.</p>
                  <p className="mt-1 text-xs text-subtle">
                    Add an adapter to the backend registry, then reload this page.
                  </p>
                </div>
              )}
            </div>
            <div className="mt-6 flex flex-col gap-3">
              <button className="btn-primary" onClick={onStart} disabled={running || importedCount === 0 || sources.length === 0}>
                <Play className="h-4 w-4" /> Start verification
              </button>
              <button className="btn-danger" onClick={onCancel} disabled={!running}>
                <CircleStop className="h-4 w-4" /> Cancel verification
              </button>
            </div>
          </div>
          <div className="card p-6">
            <h2 className="text-sm font-semibold text-ink">Ready to verify</h2>
            <p className="mt-2 text-sm text-muted">
              {importedCount} reference{importedCount === 1 ? '' : 's'} imported.
            </p>
            <div className="mt-4 rounded-lg bg-canvas p-4 text-xs leading-relaxed text-muted">
              Verification is evidence-preserving: every query, candidate, URL and timestamp is stored.
              Absence in a catalog means “not in this catalog”, not “invalid publication”.
            </div>
            <button className="btn-secondary mt-4" onClick={() => onStepChange(1)}>
              <ArrowLeft className="h-4 w-4" /> Back to preview
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

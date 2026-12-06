import { useRef, useState } from 'react'
import { CircleStop, FileUp, ListOrdered, Play, UploadCloud } from 'lucide-react'

interface Props {
  text: string
  setText: (value: string) => void
  sources: string[]
  onToggleSource: (source: string) => void
  onImportText: () => void
  onImportFile: (file: File) => void
  onStart: () => void
  onCancel: () => void
  running: boolean
  importedCount: number
  error: string | null
}

const sourceOptions = [
  { id: 'wsc', label: 'World Spider Catalog', hint: 'Bibliography records' },
  { id: 'scholar', label: 'Google Scholar', hint: 'Authorized provider required' },
]

export default function InputPanel({
  text,
  setText,
  sources,
  onToggleSource,
  onImportText,
  onImportFile,
  onStart,
  onCancel,
  running,
  importedCount,
  error,
}: Props) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const handleFile = (file?: File) => {
    if (file) onImportFile(file)
    if (fileRef.current) fileRef.current.value = ''
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">New verification</h1>
        <p className="mt-1 text-sm text-slate-500">
          Paste a bibliography or upload a file. Original citations are preserved exactly.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card p-5 lg:col-span-3">
          <div className="mb-3 flex items-center justify-between">
            <label className="text-sm font-semibold text-slate-800" htmlFor="bibliography">
              Bibliography text
            </label>
            <span className="text-xs text-slate-400">TXT, DOCX, PDF, XLSX, CSV</span>
          </div>
          <textarea
            id="bibliography"
            className="input min-h-[320px] resize-y font-serif leading-relaxed"
            placeholder={'1. Author, A. B. & Coauthor, C. (2024). Publication title. Journal 12(3): 45-60. doi: 10.xxxx/yyyy'}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button className="btn-secondary" onClick={onImportText} disabled={!text.trim() || running}>
              <ListOrdered className="h-4 w-4" /> Parse references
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
            <span className="ml-auto text-sm text-slate-500">
              {importedCount > 0 ? `${importedCount} references imported` : 'No references imported yet'}
            </span>
          </div>
          <div
            className={`mt-4 rounded-lg border border-dashed p-4 text-center text-xs transition ${dragging ? 'border-indigo-400 bg-indigo-50' : 'border-slate-200 text-slate-400'}`}
            onDragOver={(event) => {
              event.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault()
              setDragging(false)
              handleFile(event.dataTransfer.files?.[0])
            }}
          >
            <UploadCloud className="mx-auto mb-1 h-5 w-5" /> Drop a bibliography file here
          </div>
        </div>

        <div className="space-y-6 lg:col-span-2">
          <div className="card p-5">
            <h2 className="text-sm font-semibold text-slate-800">Sources</h2>
            <p className="mt-1 text-xs text-slate-500">Both sources are searched independently.</p>
            <div className="mt-4 space-y-3">
              {sourceOptions.map((option) => (
                <label
                  key={option.id}
                  className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-3 hover:bg-slate-50"
                >
                  <input
                    type="checkbox"
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    checked={sources.includes(option.id)}
                    onChange={() => onToggleSource(option.id)}
                  />
                  <span>
                    <span className="block text-sm font-medium text-slate-800">{option.label}</span>
                    <span className="block text-xs text-slate-500">{option.hint}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>

          <div className="card p-5">
            <h2 className="text-sm font-semibold text-slate-800">Run verification</h2>
            <p className="mt-1 text-xs text-slate-500">
              Requires at least one imported reference and one selected source.
            </p>
            <div className="mt-4 flex flex-col gap-3">
              <button
                className="btn-primary"
                onClick={onStart}
                disabled={running || importedCount === 0 || sources.length === 0}
              >
                <Play className="h-4 w-4" /> Start verification
              </button>
              <button className="btn-danger" onClick={onCancel} disabled={!running}>
                <CircleStop className="h-4 w-4" /> Cancel verification
              </button>
            </div>
          </div>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              {error}
            </div>
          )}
          {!running && importedCount === 0 && (
            <div className="rounded-lg border border-indigo-100 bg-indigo-50 p-4 text-xs leading-relaxed text-indigo-800">
              Google Scholar direct access is disabled by default. Configure an authorized provider
              (SerpAPI or Serper) via backend environment variables; otherwise Scholar is reported
              as a search error and WSC verification still proceeds.
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

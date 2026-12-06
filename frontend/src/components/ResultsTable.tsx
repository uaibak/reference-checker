import { useMemo, useState } from 'react'
import { Eye, Search } from 'lucide-react'
import type { Reference } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  references: Reference[]
  onInspect: (id: number) => void
}

export default function ResultsTable({ references, onInspect }: Props) {
  const [filter, setFilter] = useState('')
  const visible = useMemo(() => {
    const needle = filter.toLowerCase().trim()
    if (!needle) return references
    return references.filter((reference) =>
      [reference.reference_number, reference.original_citation, reference.title, reference.first_author, reference.doi]
        .some((value) => value?.toLowerCase().includes(needle)),
    )
  }, [filter, references])

  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-5">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Verification results</h2>
          <p className="mt-1 text-xs text-slate-500">{visible.length} references shown</p>
        </div>
        <div className="relative w-full max-w-xs">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Filter by title, author or DOI"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-[1400px] w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3 font-medium">No.</th>
              <th className="px-4 py-3 font-medium">Original citation</th>
              <th className="px-4 py-3 font-medium">Title</th>
              <th className="px-4 py-3 font-medium">Author</th>
              <th className="px-4 py-3 font-medium">Year</th>
              <th className="px-4 py-3 font-medium">WSC</th>
              <th className="px-4 py-3 font-medium">Scholar</th>
              <th className="px-4 py-3 font-medium">WSC match</th>
              <th className="px-4 py-3 font-medium">Scholar match</th>
              <th className="px-4 py-3 font-medium">Similarity</th>
              <th className="px-4 py-3 font-medium">Combined status</th>
              <th className="px-4 py-3 font-medium">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {visible.map((reference) => (
              <tr key={reference.id} className="hover:bg-slate-50/70">
                <td className="px-4 py-3 font-mono text-xs text-slate-500">
                  {reference.reference_number ?? `#${reference.id}`}
                </td>
                <td className="max-w-[320px] px-4 py-3 text-xs text-slate-600">
                  <p className="line-clamp-3 whitespace-pre-line" title={reference.original_citation}>
                    {reference.original_citation}
                  </p>
                  {reference.needs_review && (
                    <span className="mt-1 inline-block rounded bg-amber-50 px-1.5 py-0.5 text-[10px] text-amber-700">
                      parse review
                    </span>
                  )}
                </td>
                <td className="max-w-[280px] px-4 py-3 text-xs text-slate-700">
                  <span className="line-clamp-3" title={reference.title ?? ''}>
                    {reference.title ?? '—'}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs text-slate-700">{reference.first_author ?? '—'}</td>
                <td className="px-4 py-3 text-xs tabular-nums text-slate-700">{reference.year ?? '—'}</td>
                <td className="px-4 py-3"><StatusBadge status={reference.wsc_status} /></td>
                <td className="px-4 py-3"><StatusBadge status={reference.scholar_status} /></td>
                <td className="max-w-[220px] px-4 py-3 text-xs text-slate-600">
                  <span className="line-clamp-2" title={reference.wsc_match ?? ''}>
                    {reference.wsc_match ?? '—'}
                  </span>
                </td>
                <td className="max-w-[220px] px-4 py-3 text-xs text-slate-600">
                  <span className="line-clamp-2" title={reference.scholar_match ?? ''}>
                    {reference.scholar_match ?? '—'}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs tabular-nums text-slate-700">
                  {reference.similarity ? `${reference.similarity.toFixed(1)}%` : '—'}
                </td>
                <td className="px-4 py-3"><StatusBadge status={reference.combined_status} /></td>
                <td className="px-4 py-3">
                  <button
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    onClick={() => onInspect(reference.id)}
                  >
                    <Eye className="h-3.5 w-3.5" /> Inspect
                  </button>
                </td>
              </tr>
            ))}
            {visible.length === 0 && (
              <tr>
                <td colSpan={12} className="px-4 py-12 text-center text-sm text-slate-500">
                  No references match the filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

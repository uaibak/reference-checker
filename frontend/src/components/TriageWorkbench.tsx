import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, Check, ChevronRight, Download, ExternalLink, Keyboard, RefreshCw, Search, X } from 'lucide-react'
import type { Candidate, Match, Reference, ReferenceDetail, Review } from '../types'
import StatusBadge from './StatusBadge'

type Queue = 'all' | 'review' | 'verified' | 'errors' | 'notfound'

interface Props {
  references: Reference[]
  detail: ReferenceDetail | null
  onSelect: (id: number) => void
  onDecision: (id: number, source: string | null, candidateId: number | null, decision: string, note: string) => void
  onReRun: (ids: number[]) => void
  onMarkReviewed: (ids: number[]) => void
  onExport: () => void
}

const queues: { id: Queue; label: string; hint: string }[] = [
  { id: 'all', label: 'All', hint: 'Every reference' },
  { id: 'review', label: 'Needs review', hint: 'Uncertain or incomplete' },
  { id: 'verified', label: 'Verified', hint: 'Located in a source' },
  { id: 'errors', label: 'Errors', hint: 'Search or incomplete' },
  { id: 'notfound', label: 'Not located', hint: 'No source match' },
]

function queueFor(reference: Reference): Queue[] {
  const status = `${reference.combined_status} ${reference.wsc_status} ${reference.scholar_status}`.toUpperCase()
  const result: Queue[] = ['all']
  if (reference.needs_review || status.includes('MANUAL') || status.includes('POSSIBLE') || status.includes('PARTIAL') || status.includes('REVIEW')) result.push('review')
  if (status.includes('VERIFIED')) result.push('verified')
  if (status.includes('ERROR') || status.includes('INCOMPLETE')) result.push('errors')
  if (status.includes('NOT FOUND') || status.includes('NOT LOCATED')) result.push('notfound')
  return result
}

function bestCandidate(detail: ReferenceDetail | null, source: string): { candidate: Candidate | null; match: Match | null } {
  if (!detail) return { candidate: null, match: null }
  const match = detail.matches.find((item) => item.source === source) ?? null
  const candidate = match?.selected_candidate_id
    ? detail.candidates.find((item) => item.id === match.selected_candidate_id) ?? null
    : detail.candidates.find((item) => item.source === source) ?? null
  return { candidate, match }
}

function EvidenceTable({ detail }: { detail: ReferenceDetail }) {
  const rows = detail.matches.flatMap((match) => match.evidence)
  if (!rows.length) return <p className="text-sm text-slate-500">No evidence recorded.</p>
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <table className="w-full text-left text-xs">
        <thead className="bg-slate-50 text-slate-500">
          <tr>
            <th className="px-3 py-2 font-medium">Field</th>
            <th className="px-3 py-2 font-medium">Submitted</th>
            <th className="px-3 py-2 font-medium">Retrieved</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.slice(0, 10).map((row, index) => (
            <tr key={`${row.field}-${index}`}>
              <td className="px-3 py-2 font-medium capitalize text-slate-700">{row.field}</td>
              <td className="max-w-[220px] break-words px-3 py-2 text-slate-600">{row.submitted || '—'}</td>
              <td className="max-w-[220px] break-words px-3 py-2 text-slate-600">{row.retrieved || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SourceCard({ detail, source }: { detail: ReferenceDetail; source: 'wsc' | 'scholar' }) {
  const { candidate, match } = bestCandidate(detail, source)
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          {source === 'wsc' ? 'World Spider Catalog' : 'Google Scholar'}
        </p>
        {match && <StatusBadge status={match.source_status} compact />}
      </div>
      {candidate ? (
        <>
          <p className="mt-2 text-sm font-medium text-slate-900">{candidate.title || 'Untitled record'}</p>
          <p className="mt-1 text-xs text-slate-600">{(candidate.authors || []).join(', ') || '—'} · {candidate.year || '—'}</p>
          <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
            {match && <span>Title {match.title_similarity.toFixed(0)}%</span>}
            {match && <span>Authors {match.author_similarity.toFixed(0)}%</span>}
            {candidate.citation_count !== null && candidate.citation_count !== undefined && <span>{candidate.citation_count} citations</span>}
            {candidate.url && (
              <a className="inline-flex items-center gap-1 text-indigo-600 hover:underline" href={candidate.url} target="_blank" rel="noreferrer">
                Open record <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </>
      ) : (
        <p className="mt-2 text-sm text-slate-500">No candidate record retrieved.</p>
      )}
    </div>
  )
}

export default function TriageWorkbench({
  references,
  detail,
  onSelect,
  onDecision,
  onReRun,
  onMarkReviewed,
  onExport,
}: Props) {
  const [queue, setQueue] = useState<Queue>('all')
  const [filter, setFilter] = useState('')
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const [note, setNote] = useState('')
  const [showHelp, setShowHelp] = useState(false)

  const counts = useMemo(() => {
    const result: Record<Queue, number> = { all: references.length, review: 0, verified: 0, errors: 0, notfound: 0 }
    for (const reference of references) {
      for (const item of queueFor(reference)) result[item] += 1
    }
    return result
  }, [references])

  const visible = useMemo(() => {
    const needle = filter.toLowerCase().trim()
    return references.filter((reference) => {
      if (!queueFor(reference).includes(queue)) return false
      if (!needle) return true
      return [reference.reference_number, reference.title, reference.first_author, reference.doi, reference.original_citation]
        .some((value) => value?.toLowerCase().includes(needle))
    })
  }, [filter, queue, references])

  const currentIndex = detail ? visible.findIndex((item) => item.id === detail.id) : -1

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement
      if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA') return
      if (event.key === '?') { setShowHelp((value) => !value); return }
      if (event.key === 'j' || event.key === 'k') {
        event.preventDefault()
        const next = currentIndex + (event.key === 'j' ? 1 : -1)
        if (next >= 0 && next < visible.length) onSelect(visible[next].id)
      }
      if (!detail) return
      if (event.key === 'a') onDecision(detail.id, 'wsc', bestCandidate(detail, 'wsc').candidate?.id ?? null, 'ACCEPT', note)
      if (event.key === 'r') onDecision(detail.id, 'wsc', bestCandidate(detail, 'wsc').candidate?.id ?? null, 'REJECT', note)
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [currentIndex, detail, note, onDecision, onSelect, visible])

  const toggleSelected = (id: number) => {
    setSelectedIds((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id])
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Triage workspace</h1>
          <p className="mt-1 text-sm text-slate-500">Decide quickly. Evidence stays attached to every reference.</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary" onClick={() => onReRun(selectedIds)} disabled={!selectedIds.length}>
            <RefreshCw className="h-4 w-4" /> Re-run selected
          </button>
          <button className="btn-secondary" onClick={() => onMarkReviewed(selectedIds)} disabled={!selectedIds.length}>
            <Check className="h-4 w-4" /> Mark reviewed
          </button>
          <button className="btn-secondary" onClick={onExport}>
            <Download className="h-4 w-4" /> Export
          </button>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[220px_minmax(360px,1fr)_minmax(480px,1.3fr)]">
        <aside className="card h-fit p-3">
          <p className="px-2 py-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Queues</p>
          <div className="space-y-1">
            {queues.map((item) => (
              <button
                key={item.id}
                onClick={() => setQueue(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition ${queue === item.id ? 'bg-indigo-50 text-indigo-700' : 'text-slate-600 hover:bg-slate-50'}`}
              >
                <span>
                  <span className="block font-medium">{item.label}</span>
                  <span className="block text-[11px] text-slate-400">{item.hint}</span>
                </span>
                <span className="text-xs font-semibold tabular-nums">{counts[item.id]}</span>
              </button>
            ))}
          </div>
          <div className="mt-4 border-t border-slate-100 px-2 pt-4 text-xs text-slate-500">
            <Keyboard className="mb-1 h-4 w-4" />
            <button className="underline" onClick={() => setShowHelp((value) => !value)}>Keyboard shortcuts</button>
          </div>
          {showHelp && (
            <div className="mt-2 rounded-lg bg-slate-50 p-3 text-[11px] text-slate-600">
              <p><kbd>j</kbd>/<kbd>k</kbd> move</p>
              <p><kbd>a</kbd> accept WSC candidate</p>
              <p><kbd>r</kbd> reject WSC candidate</p>
              <p><kbd>?</kbd> toggle help</p>
            </div>
          )}
        </aside>

        <section className="card overflow-hidden">
          <div className="border-b border-slate-200 p-3">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                className="input pl-9"
                placeholder="Filter title, author, DOI or citation"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              />
            </div>
          </div>
          <div className="max-h-[720px] overflow-y-auto">
            {visible.map((reference) => (
              <div
                key={reference.id}
                className={`flex cursor-pointer items-start gap-3 border-b border-slate-100 p-4 transition ${detail?.id === reference.id ? 'bg-indigo-50/70' : 'hover:bg-slate-50'}`}
                onClick={() => onSelect(reference.id)}
              >
                <input
                  type="checkbox"
                  className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600"
                  checked={selectedIds.includes(reference.id)}
                  onChange={() => toggleSelected(reference.id)}
                  onClick={(event) => event.stopPropagation()}
                  aria-label={`Select reference ${reference.reference_number ?? reference.id}`}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-slate-500">{reference.reference_number ?? `#${reference.id}`}</span>
                    <ChevronRight className="h-4 w-4 text-slate-400" />
                  </div>
                  <p className="mt-1 line-clamp-2 text-sm font-medium text-slate-900">{reference.title || reference.original_citation}</p>
                  <p className="mt-1 text-xs text-slate-500">{[reference.first_author, reference.year].filter(Boolean).join(' · ')}</p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <StatusBadge status={reference.combined_status} compact />
                    {reference.review_status && <StatusBadge status={reference.review_status} compact />}
                  </div>
                  <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-indigo-500" style={{ width: `${Math.min(100, reference.similarity)}%` }} />
                  </div>
                </div>
              </div>
            ))}
            {!visible.length && <p className="p-8 text-center text-sm text-slate-500">No references in this queue.</p>}
          </div>
        </section>

        <section className="card max-h-[820px] overflow-y-auto p-6">
          {!detail ? (
            <div className="flex h-full min-h-[300px] items-center justify-center text-sm text-slate-500">
              Select a reference to inspect evidence.
            </div>
          ) : (
            <div className="space-y-6">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-lg font-semibold text-slate-900">{detail.title || 'Untitled reference'}</h2>
                  <StatusBadge status={detail.combined_status} />
                </div>
                <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-serif text-xs leading-relaxed text-slate-600">
                  {detail.original_citation}
                </pre>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-900">Candidate records</h3>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <SourceCard detail={detail} source="wsc" />
                  <SourceCard detail={detail} source="scholar" />
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-900">Evidence comparison</h3>
                <div className="mt-3"><EvidenceTable detail={detail} /></div>
              </div>

              <div className="rounded-lg border border-indigo-100 bg-indigo-50 p-4">
                <h3 className="text-sm font-semibold text-indigo-900">Decision</h3>
                <textarea
                  className="input mt-3 min-h-[72px] bg-white"
                  placeholder="Optional note for the audit trail"
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  <button className="btn-primary" onClick={() => onDecision(detail.id, 'wsc', bestCandidate(detail, 'wsc').candidate?.id ?? null, 'ACCEPT', note)}>
                    <Check className="h-4 w-4" /> Accept WSC
                  </button>
                  <button className="btn-secondary" onClick={() => onDecision(detail.id, 'scholar', bestCandidate(detail, 'scholar').candidate?.id ?? null, 'ACCEPT', note)}>
                    <Check className="h-4 w-4" /> Accept Scholar
                  </button>
                  <button className="btn-danger" onClick={() => onDecision(detail.id, null, null, 'REJECT', note)}>
                    <X className="h-4 w-4" /> Reject
                  </button>
                  <button className="btn-secondary" onClick={() => onDecision(detail.id, null, null, 'UNCERTAIN', note)}>
                    <AlertCircle className="h-4 w-4" /> Uncertain
                  </button>
                </div>
              </div>

              {detail.reviews.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">Review history</h3>
                  <div className="mt-3 space-y-2">
                    {detail.reviews.map((review: Review) => (
                      <div key={review.id} className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                        <StatusBadge status={review.decision} compact /> <span>{review.source ?? 'general'}</span>
                        {review.note && <p className="mt-1">“{review.note}”</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

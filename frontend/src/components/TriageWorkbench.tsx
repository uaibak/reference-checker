import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, Check, ChevronRight, Download, ExternalLink, Keyboard, RefreshCw, Search, X } from 'lucide-react'
import type { Attempt, Candidate, Match, Reference, ReferenceDetail, Review, SourceInfo } from '../types'
import StatusBadge from './StatusBadge'

type Queue = 'all' | 'review' | 'verified' | 'errors' | 'notfound'

interface Props {
  references: Reference[]
  detail: ReferenceDetail | null
  availableSources: SourceInfo[]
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
  const sourceStatuses = Object.values(reference.source_results ?? {}).map((item) => item.status)
  const status = `${reference.combined_status} ${sourceStatuses.join(' ')}`.toUpperCase()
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
    : null
  return { candidate, match }
}

function labelFor(source: string, sources: SourceInfo[]) {
  const known = sources.find((item) => item.key === source)?.label
  if (known) return known
  return source.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function sourcesForDetail(detail: ReferenceDetail | null, availableSources: SourceInfo[]): string[] {
  if (!detail) return []
  const keys = new Set<string>(Object.keys(detail.source_results ?? {}))
  const ordered = availableSources.filter((source) => keys.has(source.key)).map((source) => source.key)
  const extras = [...keys].filter((key) => !ordered.includes(key)).sort()
  return [...ordered, ...extras]
}

function EvidenceTable({
  detail,
  sources,
  allowedSources,
}: {
  detail: ReferenceDetail
  sources: SourceInfo[]
  allowedSources: string[]
}) {
  const rows = detail.matches
    .filter((match) => allowedSources.includes(match.source))
    .flatMap((match) => match.evidence.map((row) => ({ ...row, source: match.source })))
  if (!rows.length) return <p className="text-sm text-subtle">No evidence recorded.</p>
  return (
    <div className="max-h-80 overflow-auto rounded-lg border border-line">
      <table className="w-full text-left text-xs">
        <thead className="sticky top-0 z-10 bg-canvas text-subtle">
          <tr>
            <th className="px-3 py-2 font-medium">Source</th>
            <th className="px-3 py-2 font-medium">Field</th>
            <th className="px-3 py-2 font-medium">Submitted</th>
            <th className="px-3 py-2 font-medium">Retrieved</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.slice(0, 10).map((row, index) => (
            <tr key={`${row.source}-${row.field}-${index}`}>
              <td className="px-3 py-2 font-medium text-brand-600">{labelFor(row.source, sources)}</td>
              <td className="px-3 py-2 font-medium capitalize text-ink">{row.field}</td>
              <td className="max-w-[220px] break-words px-3 py-2 text-muted">{row.submitted || '—'}</td>
              <td className="max-w-[220px] break-words px-3 py-2 text-muted">{row.retrieved || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function AttemptList({
  detail,
  sources,
  allowedSources,
}: {
  detail: ReferenceDetail
  sources: SourceInfo[]
  allowedSources: string[]
}) {
  const attempts: Attempt[] = detail.attempts
    .filter((attempt) => allowedSources.includes(attempt.source))
    .slice(0, 12)
  if (!attempts.length) return <p className="text-sm text-subtle">No search attempts recorded.</p>
  return (
    <div className="space-y-2">
      {attempts.map((attempt) => (
        <details key={attempt.id} className="rounded-lg border border-line bg-white p-3 text-xs">
          <summary className="flex cursor-pointer flex-wrap items-center gap-2">
            <span className="font-medium text-brand-600">{labelFor(attempt.source, sources)}</span>
            <span className="text-subtle">{attempt.strategy}</span>
            <StatusBadge status={attempt.status} compact />
          </summary>
          <dl className="mt-3 grid gap-2 sm:grid-cols-2">
            <div>
              <dt className="font-medium text-subtle">Query</dt>
              <dd className="evidence-font mt-0.5 break-all text-ink">{attempt.query || '—'}</dd>
            </div>
            <div>
              <dt className="font-medium text-subtle">URL</dt>
              <dd className="mt-0.5 break-all">
                {attempt.url ? (
                  <a className="text-brand-600 hover:underline" href={attempt.url} target="_blank" rel="noreferrer">
                    {attempt.url}
                  </a>
                ) : '—'}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-subtle">Results</dt>
              <dd className="mt-0.5 text-ink">{attempt.result_count} · retries {attempt.retries}</dd>
            </div>
            <div>
              <dt className="font-medium text-subtle">Retrieved</dt>
              <dd className="mt-0.5 text-ink">{attempt.retrieved_at}</dd>
            </div>
          </dl>
          {attempt.error_message && <p className="mt-2 text-danger-700">{attempt.error_message}</p>}
          {attempt.raw_excerpt && (
            <pre className="evidence-font mt-2 max-h-32 overflow-auto whitespace-pre-wrap rounded bg-canvas p-2 text-muted">
              {attempt.raw_excerpt}
            </pre>
          )}
        </details>
      ))}
    </div>
  )
}

function statusAccent(status?: string): string {
  const value = (status ?? '').toUpperCase()
  if (value.includes('ERROR')) return 'border-l-danger-700'
  if (value.includes('FOUND') || value.includes('VERIFIED')) return 'border-l-ok-700'
  if (value.includes('POSSIBLE') || value.includes('REVIEW')) return 'border-l-warn-700'
  return 'border-l-line'
}

function SourceCard({ detail, source, label }: { detail: ReferenceDetail; source: string; label: string }) {
  const { candidate, match } = bestCandidate(detail, source)
  const reportedStatus = match?.source_status ?? detail.source_results?.[source]?.status
  return (
    <div className={`rounded-lg border border-line border-l-[3px] ${statusAccent(reportedStatus)} p-4`}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-subtle">{label}</p>
        {reportedStatus && <StatusBadge status={reportedStatus} compact />}
      </div>
      {candidate ? (
        <>
          <p className="mt-2 text-sm font-medium text-ink">{candidate.title || 'Untitled record'}</p>
          <p className="mt-1 text-xs text-muted">{(candidate.authors || []).join(', ') || '—'} · {candidate.year || '—'}</p>
          <div className="mt-2 flex flex-wrap gap-3 text-xs text-subtle">
            {match && <span>Title {match.title_similarity.toFixed(0)}%</span>}
            {match && <span>Authors {match.author_similarity.toFixed(0)}%</span>}
            {candidate.citation_count !== null && candidate.citation_count !== undefined && <span>{candidate.citation_count} citations</span>}
            {candidate.url && (
              <a className="inline-flex items-center gap-1 text-brand-600 hover:underline" href={candidate.url} target="_blank" rel="noreferrer">
                Open record <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
          {!!match?.differences?.length && (
            <p className="mt-2 text-[11px] text-amber-700">{match.differences.slice(0, 2).join(' · ')}</p>
          )}
        </>
      ) : (
        <p className="mt-2 text-sm text-subtle">No candidate record retrieved.</p>
      )}
    </div>
  )
}

export default function TriageWorkbench({
  references,
  detail,
  availableSources,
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

  const detailSources = useMemo(
    () => sourcesForDetail(detail, availableSources),
    [availableSources, detail],
  )
  const acceptSources = useMemo(
    () => detail ? detailSources.filter((source) => bestCandidate(detail, source).candidate) : [],
    [detail, detailSources],
  )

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
      const primarySource = detailSources.find((source) => bestCandidate(detail, source).candidate) ?? detailSources[0]
      if (event.key === 'a' && primarySource) {
        onDecision(detail.id, primarySource, bestCandidate(detail, primarySource).candidate?.id ?? null, 'ACCEPT', note)
      }
      if (event.key === 'r') onDecision(detail.id, null, null, 'REJECT', note)
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [currentIndex, detail, detailSources, note, onDecision, onSelect, visible])

  const toggleSelected = (id: number) => {
    setSelectedIds((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id])
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Triage workspace</h1>
          <p className="mt-1 text-sm text-subtle">Decide quickly. Evidence stays attached to every reference.</p>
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

      <div className="grid min-w-0 gap-5 xl:grid-cols-[220px_minmax(320px,1fr)_minmax(420px,1.3fr)]">
        <aside className="card h-fit p-3">
          <p className="px-2 py-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Queues</p>
          <div className="space-y-1">
            {queues.map((item) => (
              <button
                key={item.id}
                onClick={() => setQueue(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition ${queue === item.id ? 'bg-brand-50 text-brand-700' : 'text-muted hover:bg-canvas'}`}
              >
                <span>
                  <span className="block font-medium">{item.label}</span>
                  <span className="block text-[11px] text-slate-400">{item.hint}</span>
                </span>
                <span className="text-xs font-semibold tabular-nums">{counts[item.id]}</span>
              </button>
            ))}
          </div>
          <div className="mt-4 border-t border-slate-100 px-2 pt-4 text-xs text-subtle">
            <Keyboard className="mb-1 h-4 w-4" />
            <button className="underline" onClick={() => setShowHelp((value) => !value)}>Keyboard shortcuts</button>
          </div>
          {showHelp && (
            <div className="mt-2 rounded-lg bg-canvas p-3 text-[11px] text-muted">
              <p><kbd>j</kbd>/<kbd>k</kbd> move</p>
              <p><kbd>a</kbd> accept best candidate</p>
              <p><kbd>r</kbd> reject reference</p>
              <p><kbd>?</kbd> toggle help</p>
            </div>
          )}
        </aside>

        <section className="card min-w-0 overflow-hidden">
          <div className="relative z-10 shrink-0 border-b border-line bg-surface p-4">
            <label className="flex h-10 items-center gap-2 rounded-lg border border-line bg-surface px-3 shadow-sm transition focus-within:border-brand-600 focus-within:ring-2 focus-within:ring-brand-50">
              <Search className="h-4 w-4 shrink-0 text-subtle" aria-hidden="true" />
              <span className="sr-only">Filter references</span>
              <input
                className="w-full min-w-0 border-0 bg-transparent py-2 text-sm text-ink outline-none placeholder:text-subtle focus:ring-0"
                placeholder="Filter title, author, DOI or citation"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              />
            </label>
          </div>
          <div className="max-h-[720px] min-h-0 overflow-y-auto">
            {visible.map((reference) => (
              <div
                key={reference.id}
                className={`flex cursor-pointer items-start gap-3 border-b border-slate-100 p-4 transition ${
                  detail?.id === reference.id
                    ? 'border-l-[3px] border-l-brand-600 bg-brand-50 pl-3'
                    : 'border-l-[3px] border-l-transparent hover:bg-canvas'
                }`}
                onClick={() => onSelect(reference.id)}
              >
                <input
                  type="checkbox"
                  className="mt-1 h-4 w-4 rounded border-line text-brand-600 focus:ring-brand-600"
                  checked={selectedIds.includes(reference.id)}
                  onChange={() => toggleSelected(reference.id)}
                  onClick={(event) => event.stopPropagation()}
                  aria-label={`Select reference ${reference.reference_number ?? reference.id}`}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-subtle">{reference.reference_number ?? `#${reference.id}`}</span>
                    <ChevronRight className="h-4 w-4 text-slate-400" />
                  </div>
                  <p className="mt-1 line-clamp-2 text-sm font-medium text-ink">{reference.title || reference.original_citation}</p>
                  <p className="mt-1 text-xs text-subtle">{[reference.first_author, reference.year].filter(Boolean).join(' · ')}</p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <StatusBadge status={reference.combined_status} compact />
                    {reference.review_status && <StatusBadge status={reference.review_status} compact />}
                    {Object.entries(reference.source_results ?? {}).map(([source, result]) => (
                      <span key={source} className="inline-flex items-center gap-1 rounded bg-surface px-1.5 py-0.5 text-[10px] text-subtle ring-1 ring-line">
                        {labelFor(source, availableSources)}
                        <StatusBadge status={result.status} compact />
                      </span>
                    ))}
                  </div>
                  <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-indigo-500" style={{ width: `${Math.min(100, reference.similarity)}%` }} />
                  </div>
                </div>
              </div>
            ))}
            {!visible.length && (
              <div className="p-8 text-center">
                <p className="text-sm font-medium text-ink">No references in this queue.</p>
                <p className="mt-1 text-xs text-subtle">
                  Try another queue, clear the filter, or import a new bibliography.
                </p>
              </div>
            )}
          </div>
        </section>

        <section className="card min-w-0 max-h-[820px] overflow-y-auto p-6">
          {!detail ? (
            <div className="flex h-full min-h-[300px] items-center justify-center text-sm text-subtle">
              Select a reference to inspect evidence.
            </div>
          ) : (
            <div className="space-y-6">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-lg font-semibold text-ink">{detail.title || 'Untitled reference'}</h2>
                  <StatusBadge status={detail.combined_status} />
                </div>
                <pre className="mt-3 whitespace-pre-wrap rounded-lg bg-canvas p-3 font-serif text-xs leading-relaxed text-muted">
                  {detail.original_citation}
                </pre>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-ink">Candidate records</h3>
                {detailSources.length ? (
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    {detailSources.map((source) => (
                      <SourceCard
                        key={source}
                        detail={detail}
                        source={source}
                        label={labelFor(source, availableSources)}
                      />
                    ))}
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-subtle">No sources have been run for this reference.</p>
                )}
              </div>

              <div>
                <h3 className="text-sm font-semibold text-ink">Evidence comparison</h3>
                <div className="mt-3">
                  <EvidenceTable detail={detail} sources={availableSources} allowedSources={detailSources} />
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-ink">Search attempts</h3>
                <div className="mt-3">
                  <AttemptList detail={detail} sources={availableSources} allowedSources={detailSources} />
                </div>
              </div>

              <div className="rounded-lg border border-brand-600/20 bg-brand-50 p-4">
                <h3 className="text-sm font-semibold text-brand-700">Decision</h3>
                <textarea
                  className="input mt-3 min-h-[72px] bg-white"
                  placeholder="Optional note for the audit trail"
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  {acceptSources.map((source, index) => (
                    <button
                      key={source}
                      className={index === 0 ? 'btn-primary' : 'btn-secondary'}
                      onClick={() => onDecision(detail.id, source, bestCandidate(detail, source).candidate?.id ?? null, 'ACCEPT', note)}
                    >
                      <Check className="h-4 w-4" /> Accept {labelFor(source, availableSources)}
                    </button>
                  ))}
                  {!acceptSources.length && (
                    <p className="w-full text-xs text-subtle">No candidate is available to accept.</p>
                  )}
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
                  <h3 className="text-sm font-semibold text-ink">Review history</h3>
                  <div className="mt-3 space-y-2">
                    {detail.reviews.map((review: Review) => (
                      <div key={review.id} className="rounded-lg bg-canvas p-3 text-xs text-muted">
                        <StatusBadge status={review.decision} compact />{' '}
                        <span>{review.source ? labelFor(review.source, availableSources) : 'general'}</span>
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

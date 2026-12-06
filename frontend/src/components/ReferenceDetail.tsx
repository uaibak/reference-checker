import { ExternalLink, X } from 'lucide-react'
import type { Attempt, Candidate, ReferenceDetail as Detail } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  detail: Detail | null
  onClose: () => void
}

function Field({ label, value }: { label: string; value?: string | number | null }) {
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 break-words text-sm text-slate-800">{value || '—'}</p>
    </div>
  )
}

function AttemptBlock({ attempt }: { attempt: Attempt }) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-slate-800">{attempt.strategy.replace(/_/g, ' ')}</p>
          <p className="mt-1 break-all font-mono text-[11px] text-slate-500">{attempt.query || '—'}</p>
        </div>
        <StatusBadge status={attempt.status} />
      </div>
      <p className="mt-2 text-xs text-slate-500">
        {attempt.result_count} results · {attempt.retries} retries ·{' '}
        {new Date(attempt.retrieved_at).toLocaleString()}
      </p>
      {attempt.error_message && (
        <p className="mt-2 rounded bg-rose-50 p-2 text-xs text-rose-700">{attempt.error_message}</p>
      )}
      {attempt.url && (
        <a
          className="mt-2 inline-flex items-center gap-1 text-xs text-indigo-600 hover:underline"
          href={attempt.url}
          target="_blank"
          rel="noreferrer"
        >
          Search page <ExternalLink className="h-3 w-3" />
        </a>
      )}
    </div>
  )
}

function CandidateBlock({ candidate }: { candidate: Candidate }) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <p className="text-sm font-semibold text-slate-800">{candidate.title || 'Untitled record'}</p>
      <p className="mt-1 text-xs text-slate-600">
        {(candidate.authors || []).join(', ') || 'Authors not available'} · {candidate.year || '—'}
      </p>
      <p className="mt-1 text-xs text-slate-500">
        {[candidate.journal, candidate.volume, candidate.issue, candidate.pages]
          .filter(Boolean)
          .join(' ') || 'Publication details not available'}
      </p>
      <div className="mt-2 flex flex-wrap gap-3 text-xs">
        {candidate.doi && <span className="text-slate-600">DOI: {candidate.doi}</span>}
        {candidate.citation_count !== null && candidate.citation_count !== undefined && (
          <span className="text-slate-600">Citations: {candidate.citation_count}</span>
        )}
        {candidate.url && (
          <a
            className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
            href={candidate.url}
            target="_blank"
            rel="noreferrer"
          >
            Source record <ExternalLink className="h-3 w-3" />
          </a>
        )}
      </div>
      <p className="mt-2 text-[11px] text-slate-400">
        Retrieved {new Date(candidate.retrieved_at).toLocaleString()}
      </p>
    </div>
  )
}

export default function ReferenceDetail({ detail, onClose }: Props) {
  if (!detail) return null
  const wscAttempts = detail.attempts.filter((item) => item.source === 'wsc')
  const scholarAttempts = detail.attempts.filter((item) => item.source === 'scholar')
  const wscCandidates = detail.candidates.filter((item) => item.source === 'wsc')
  const scholarCandidates = detail.candidates.filter((item) => item.source === 'scholar')

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40" onClick={onClose}>
      <aside
        className="h-full w-full max-w-3xl overflow-y-auto bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-slate-200 bg-white/95 p-6 backdrop-blur">
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-indigo-600">
              Reference {detail.reference_number ?? `#${detail.id}`}
            </p>
            <h2 className="mt-1 text-lg font-semibold text-slate-900">
              {detail.title || 'Untitled reference'}
            </h2>
            <div className="mt-2 flex flex-wrap gap-2">
              <StatusBadge status={detail.wsc_status} />
              <StatusBadge status={detail.scholar_status} />
              <StatusBadge status={detail.combined_status} />
            </div>
          </div>
          <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" onClick={onClose} aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-8 p-6">
          <section>
            <h3 className="text-sm font-semibold text-slate-900">Original citation</h3>
            <pre className="mt-2 whitespace-pre-wrap rounded-lg bg-slate-50 p-4 font-serif text-sm leading-relaxed text-slate-700">
              {detail.original_citation}
            </pre>
          </section>

          <section>
            <h3 className="text-sm font-semibold text-slate-900">Parsed bibliographic information</h3>
            <div className="mt-3 grid gap-4 rounded-lg border border-slate-200 p-4 sm:grid-cols-2">
              <Field label="Authors" value={(detail.authors || []).join(', ')} />
              <Field label="First author" value={detail.first_author} />
              <Field label="Year" value={detail.year} />
              <Field label="Title" value={detail.title} />
              <Field label="Journal" value={detail.journal} />
              <Field label="Volume / Issue / Pages" value={[detail.volume, detail.issue, detail.pages].filter(Boolean).join(' / ')} />
              <Field label="DOI" value={detail.doi} />
              <Field label="Publication type" value={detail.publication_type} />
              <Field label="Parsing confidence" value={`${(detail.parsing_confidence * 100).toFixed(0)}%`} />
              <Field label="Parse notes" value={detail.parse_notes.join('; ') || 'None'} />
            </div>
          </section>

          {(['wsc', 'scholar'] as const).map((source) => {
            const attempts = source === 'wsc' ? wscAttempts : scholarAttempts
            const candidates = source === 'wsc' ? wscCandidates : scholarCandidates
            const matches = detail.matches.filter((item) => item.source === source)
            return (
              <section key={source}>
                <h3 className="text-sm font-semibold text-slate-900">
                  {source === 'wsc' ? 'World Spider Catalog' : 'Google Scholar'}
                </h3>
                <p className="mt-1 text-xs text-slate-500">Search attempts</p>
                <div className="mt-3 space-y-3">
                  {attempts.length ? attempts.map((attempt) => <AttemptBlock key={attempt.id} attempt={attempt} />) : (
                    <p className="text-sm text-slate-500">No search attempts recorded.</p>
                  )}
                </div>

                <p className="mt-6 text-xs text-slate-500">Matching records ({candidates.length})</p>
                <div className="mt-3 space-y-3">
                  {candidates.length ? candidates.map((candidate) => <CandidateBlock key={candidate.id} candidate={candidate} />) : (
                    <p className="text-sm text-slate-500">No candidate records retrieved.</p>
                  )}
                </div>

                {matches.map((match) => (
                  <div key={match.id} className="mt-4 rounded-lg bg-slate-50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-800">Similarity assessment</p>
                      <StatusBadge status={match.source_status} />
                    </div>
                    <div className="mt-3 grid grid-cols-2 gap-3 text-xs text-slate-600 sm:grid-cols-4">
                      <span>Title: {match.title_similarity.toFixed(1)}%</span>
                      <span>Authors: {match.author_similarity.toFixed(1)}%</span>
                      <span>Journal: {match.journal_similarity.toFixed(1)}%</span>
                      <span>Confidence: {(match.confidence * 100).toFixed(0)}%</span>
                      <span>Year match: {match.year_match ? 'Yes' : 'No'}</span>
                      <span>DOI match: {match.doi_match ? 'Yes' : 'No'}</span>
                    </div>
                    {match.differences.length > 0 && (
                      <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-amber-800">
                        {match.differences.map((difference, index) => <li key={index}>{difference}</li>)}
                      </ul>
                    )}
                  </div>
                ))}
              </section>
            )
          })}
        </div>
      </aside>
    </div>
  )
}

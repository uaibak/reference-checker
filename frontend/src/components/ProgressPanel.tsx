import { Activity, CircleAlert, RefreshCw } from 'lucide-react'
import type { Reference, Run } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  run: Run | null
  references: Reference[]
}

export default function ProgressPanel({ run, references }: Props) {
  if (!run) {
    return (
      <div className="card p-6">
        <p className="text-sm font-semibold text-ink">No verification run yet</p>
        <p className="mt-1 text-sm text-subtle">
          Import references, choose sources and start a run to see live progress here.
        </p>
      </div>
    )
  }

  const percent = run.total_references
    ? Math.round((run.processed_references / run.total_references) * 100)
    : 0
  const current = references.find((item) => item.id === run.current_reference_id)
  const elapsed = run.started_at
    ? (Date.now() - new Date(run.started_at).getTime()) / 1000
    : 0
  const eta = run.processed_references > 0 && elapsed > 0
    ? Math.max(0, Math.round((elapsed / run.processed_references) * (run.total_references - run.processed_references)))
    : null

  return (
    <div className="card p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="rounded-lg bg-brand-50 p-2 text-brand-600">
            <Activity className="h-5 w-5" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-ink">Run #{run.id}</h2>
            <p className="text-xs text-subtle">
              {run.processed_references} of {run.total_references} references processed
              {eta !== null && run.status === 'RUNNING' ? ` · about ${eta}s left` : ''}
            </p>
          </div>
        </div>
        <StatusBadge status={run.status} />
      </div>

      <div className="mt-5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${percent}%` }} />
      </div>
      <div className="mt-2 flex justify-between text-xs text-subtle">
        <span className="tabular-nums">{percent}% complete</span>
        <span className="font-mono text-[11px]">{run.sources.join(' + ')}</span>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg bg-canvas p-4">
          <p className="text-xs font-medium text-subtle">Current reference</p>
          <p className="mt-1 line-clamp-2 text-sm font-semibold text-ink">
            {current ? (current.title || current.original_citation) : '—'}
          </p>
        </div>
        <div className="rounded-lg bg-canvas p-4">
          <p className="text-xs font-medium text-subtle">Current stage</p>
          <p className="mt-1 flex items-center gap-2 text-sm font-semibold text-ink">
            {run.status === 'RUNNING' && <RefreshCw className="h-4 w-4 animate-spin text-brand-600" />}
            {(run.current_stage ?? 'IDLE').replace(/_/g, ' ')}
          </p>
        </div>
        <div className="rounded-lg bg-canvas p-4">
          <p className="text-xs font-medium text-subtle">Errors</p>
          <p className="mt-1 flex items-center gap-2 text-lg font-semibold tabular-nums text-ink">
            <CircleAlert className="h-4 w-4 text-danger-700" /> {run.error_count}
          </p>
        </div>
      </div>
    </div>
  )
}

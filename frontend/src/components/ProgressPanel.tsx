import { Activity, CircleAlert, RefreshCw } from 'lucide-react'
import type { Run } from '../types'
import StatusBadge from './StatusBadge'

export default function ProgressPanel({ run }: { run: Run | null }) {
  if (!run) {
    return (
      <div className="card p-6 text-sm text-slate-500">
        No verification has been started yet.
      </div>
    )
  }

  const percent = run.total_references
    ? Math.round((run.processed_references / run.total_references) * 100)
    : 0

  return (
    <div className="card p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
            <Activity className="h-5 w-5" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Run #{run.id}</h2>
            <p className="text-xs text-slate-500">
              {run.processed_references} of {run.total_references} references processed
            </p>
          </div>
        </div>
        <StatusBadge status={run.status} />
      </div>

      <div className="mt-5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-indigo-600 transition-all" style={{ width: `${percent}%` }} />
      </div>
      <div className="mt-2 flex justify-between text-xs text-slate-500">
        <span>{percent}% complete</span>
        <span>{run.sources.join(' + ')}</span>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg bg-slate-50 p-4">
          <p className="text-xs font-medium text-slate-500">Current reference</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {run.current_reference_id ?? '—'}
          </p>
        </div>
        <div className="rounded-lg bg-slate-50 p-4">
          <p className="text-xs font-medium text-slate-500">Current stage</p>
          <p className="mt-1 flex items-center gap-2 text-sm font-semibold text-slate-900">
            {run.status === 'RUNNING' && <RefreshCw className="h-4 w-4 animate-spin text-indigo-500" />}
            {run.current_stage ?? 'IDLE'}
          </p>
        </div>
        <div className="rounded-lg bg-slate-50 p-4">
          <p className="text-xs font-medium text-slate-500">Errors / retries</p>
          <p className="mt-1 flex items-center gap-2 text-lg font-semibold tabular-nums text-slate-900">
            <CircleAlert className="h-4 w-4 text-rose-500" /> {run.error_count}
          </p>
        </div>
      </div>
    </div>
  )
}

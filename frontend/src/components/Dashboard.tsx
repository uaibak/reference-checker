import {
  AlertCircle,
  BookOpenCheck,
  ClipboardList,
  Database,
  FileSearch,
  FlaskConical,
  GraduationCap,
  LoaderCircle,
  SearchX,
} from 'lucide-react'
import type { DashboardStats } from '../types'

interface Props {
  stats: DashboardStats | null
  onStart: () => void
}

export default function Dashboard({ stats, onStart }: Props) {
  const cards = [
    { label: 'Total references', value: stats?.total_references ?? 0, icon: ClipboardList, tone: 'text-indigo-600 bg-indigo-50' },
    { label: 'Processed references', value: stats?.processed_references ?? 0, icon: LoaderCircle, tone: 'text-sky-600 bg-sky-50' },
    { label: 'Verified in both', value: stats?.verified_in_both ?? 0, icon: BookOpenCheck, tone: 'text-emerald-600 bg-emerald-50' },
    { label: 'Verified in WSC', value: stats?.verified_in_wsc ?? 0, icon: Database, tone: 'text-teal-600 bg-teal-50' },
    { label: 'Verified in Scholar', value: stats?.verified_in_scholar ?? 0, icon: GraduationCap, tone: 'text-violet-600 bg-violet-50' },
    { label: 'Not located in either', value: stats?.not_located ?? 0, icon: SearchX, tone: 'text-slate-600 bg-slate-100' },
    { label: 'Manual review', value: stats?.manual_review ?? 0, icon: FlaskConical, tone: 'text-amber-600 bg-amber-50' },
    { label: 'Search errors', value: stats?.search_errors ?? 0, icon: AlertCircle, tone: 'text-rose-600 bg-rose-50' },
  ]

  const run = stats?.latest_run
  const percent = run && run.total_references
    ? Math.round((run.processed_references / run.total_references) * 100)
    : 0

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Verification dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            Independent verification against World Spider Catalog and Google Scholar.
          </p>
        </div>
        <button className="btn-primary" onClick={onStart}>
          <FileSearch className="h-4 w-4" /> New verification
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon
          return (
            <div key={card.label} className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-500">{card.label}</span>
                <span className={`rounded-lg p-2 ${card.tone}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <p className="mt-4 text-3xl font-semibold tabular-nums text-slate-900">{card.value}</p>
            </div>
          )
        })}
      </div>

      {run && (
        <div className="card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Latest verification run #{run.id}</h2>
              <p className="mt-1 text-xs text-slate-500">
                Sources: {run.sources.join(' + ')} · Status: {run.status} · Errors: {run.error_count}
              </p>
            </div>
            <span className="text-sm font-semibold tabular-nums text-indigo-600">{percent}%</span>
          </div>
          <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-indigo-600 transition-all" style={{ width: `${percent}%` }} />
          </div>
        </div>
      )}
    </div>
  )
}

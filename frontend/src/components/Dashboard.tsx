import {
  AlertCircle,
  ArrowRight,
  BookOpenCheck,
  ClipboardList,
  Database,
  FlaskConical,
  LoaderCircle,
  SearchX,
} from 'lucide-react'
import type { ConfigStatus, DashboardStats, SourceInfo } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  stats: DashboardStats | null
  config: ConfigStatus | null
  sources: SourceInfo[]
  onOpenTriage: () => void
}

export default function Dashboard({ stats, config, sources, onOpenTriage }: Props) {
  const configuredSources = sources.filter((source) => source.configured)
  const verifiedSomewhere = (stats?.verified_in_wsc ?? 0) + (stats?.verified_in_scholar ?? 0)
  const cards = [
    { label: 'Total references', value: stats?.total_references ?? 0, icon: ClipboardList, tone: 'text-indigo-600 bg-indigo-50' },
    { label: 'Processed references', value: stats?.processed_references ?? 0, icon: LoaderCircle, tone: 'text-sky-600 bg-sky-50' },
    { label: 'Verified in all sources', value: stats?.verified_in_both ?? 0, icon: BookOpenCheck, tone: 'text-emerald-600 bg-emerald-50' },
    { label: 'Verified somewhere', value: verifiedSomewhere, icon: Database, tone: 'text-teal-600 bg-teal-50' },
    { label: 'Not located', value: stats?.not_located ?? 0, icon: SearchX, tone: 'text-slate-600 bg-slate-100' },
    { label: 'Needs review', value: stats?.manual_review ?? 0, icon: FlaskConical, tone: 'text-amber-600 bg-amber-50' },
    { label: 'Search errors', value: stats?.search_errors ?? 0, icon: AlertCircle, tone: 'text-rose-600 bg-rose-50' },
    { label: 'Sources configured', value: configuredSources.length, icon: ClipboardList, tone: 'text-violet-600 bg-violet-50' },
  ]

  const run = stats?.latest_run
  const percent = run && run.total_references
    ? Math.round((run.processed_references / run.total_references) * 100)
    : 0
  const attention = (stats?.manual_review ?? 0) + (stats?.search_errors ?? 0)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Independent verification across {configuredSources.length} configured source{configuredSources.length === 1 ? '' : 's'}.
          </p>
        </div>
        <button className="btn-primary" onClick={onOpenTriage}>
          Open triage <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      <div className="card flex flex-wrap items-center justify-between gap-4 border-indigo-100 bg-indigo-50/60 p-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-indigo-700">Needs your attention</p>
          <p className="mt-1 text-sm text-slate-700">
            {attention} reference{attention === 1 ? '' : 's'} need review or had a search error.
          </p>
        </div>
        <button className="btn-secondary" onClick={onOpenTriage}>
          Review queue <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {config && (
        <div className="card flex flex-wrap items-center gap-3 p-4 text-xs text-slate-600">
          <span>Environment: <strong>{config.app_env}</strong></span>
          <span>Source mode: <strong>{config.source_mode}</strong></span>
          {!!configuredSources.length && (
            <span>Sources: <strong>{configuredSources.map((source) => source.label).join(', ')}</strong></span>
          )}
          <span>WSC: <strong>{config.wsc_adapter}</strong></span>
          <span>Scholar: <strong>{config.scholar_provider}</strong> {config.scholar_key_configured ? '(key set)' : '(no key)'}</span>
          {config.scholar_provider === 'none' && configuredSources.length === 1 && <StatusBadge status="SEARCH ERROR" compact />}
        </div>
      )}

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
                Sources: {run.sources.join(' + ')} · Errors: {run.error_count}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status={run.status} />
              <span className="text-sm font-semibold tabular-nums text-indigo-600">{percent}%</span>
            </div>
          </div>
          <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-indigo-600 transition-all" style={{ width: `${percent}%` }} />
          </div>
        </div>
      )}
    </div>
  )
}

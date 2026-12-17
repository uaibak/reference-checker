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
    { label: 'Total references', value: stats?.total_references ?? 0, icon: ClipboardList, tone: 'text-brand-600 bg-brand-50' },
    { label: 'Processed references', value: stats?.processed_references ?? 0, icon: LoaderCircle, tone: 'text-info-700 bg-info-50' },
    { label: 'Verified in all sources', value: stats?.verified_in_both ?? 0, icon: BookOpenCheck, tone: 'text-ok-700 bg-ok-50' },
    { label: 'Verified somewhere', value: verifiedSomewhere, icon: Database, tone: 'text-teal-700 bg-teal-50' },
    { label: 'Not located', value: stats?.not_located ?? 0, icon: SearchX, tone: 'text-muted bg-slate-100' },
    { label: 'Needs review', value: stats?.manual_review ?? 0, icon: FlaskConical, tone: 'text-warn-700 bg-warn-50' },
    { label: 'Search errors', value: stats?.search_errors ?? 0, icon: AlertCircle, tone: 'text-danger-700 bg-danger-50' },
    { label: 'Sources configured', value: configuredSources.length, icon: ClipboardList, tone: 'text-violet-700 bg-violet-50' },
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
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Overview</h1>
          <p className="mt-1 text-sm text-subtle">
            Independent verification across {configuredSources.length} configured source{configuredSources.length === 1 ? '' : 's'}.
          </p>
        </div>
        <button className="btn-primary" onClick={onOpenTriage}>
          Open triage <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      <div className="card flex flex-wrap items-center justify-between gap-4 border-brand-600/20 bg-brand-50 p-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">Needs your attention</p>
          <p className="mt-1 text-sm text-muted">
            {attention} reference{attention === 1 ? '' : 's'} need review or had a search error.
          </p>
        </div>
        <button className="btn-secondary" onClick={onOpenTriage}>
          Review queue <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {config && (
        <div className="card flex flex-wrap items-center gap-3 p-4 text-xs text-muted">
          <span>Environment: <strong className="font-semibold text-ink">{config.app_env}</strong></span>
          <span>Source mode: <strong className="font-semibold text-ink">{config.source_mode}</strong></span>
          {!!configuredSources.length && (
            <span>Sources: <strong className="font-semibold text-ink">{configuredSources.map((source) => source.label).join(', ')}</strong></span>
          )}
          <span>WSC: <strong className="font-semibold text-ink">{config.wsc_adapter}</strong></span>
          <span>Scholar: <strong className="font-semibold text-ink">{config.scholar_provider}</strong> {config.scholar_key_configured ? '(key set)' : '(no key)'}</span>
          {config.scholar_provider === 'none' && configuredSources.length === 1 && <StatusBadge status="SEARCH ERROR" compact />}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon
          return (
            <div key={card.label} className="card p-5">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-subtle">{card.label}</span>
                <span className={`rounded-lg p-2 ${card.tone}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <p className="mt-4 text-3xl font-semibold tabular-nums text-ink">{card.value}</p>
            </div>
          )
        })}
      </div>

      {run && (
        <div className="card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-ink">Latest verification run #{run.id}</h2>
              <p className="mt-1 text-xs text-subtle">
                Sources: {run.sources.join(' + ')} · Errors: {run.error_count}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status={run.status} />
              <span className="text-sm font-semibold tabular-nums text-brand-600">{percent}%</span>
            </div>
          </div>
          <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${percent}%` }} />
          </div>
        </div>
      )}
    </div>
  )
}

import { useCallback, useEffect, useState } from 'react'
import { ClipboardList, Download, FilePlus2, FileText, ListChecks, RotateCcw, X } from 'lucide-react'
import { api } from './api'
import { useRoute, type View } from './router'
import Dashboard from './components/Dashboard'
import ImportWizard from './components/ImportWizard'
import ProgressPanel from './components/ProgressPanel'
import TriageWorkbench from './components/TriageWorkbench'
import type {
  ConfigStatus,
  DashboardStats,
  PreviewResult,
  Reference,
  ReferenceDetail as Detail,
  Run,
  SourceInfo,
} from './types'

interface UndoState {
  reviewIds: number[]
  referenceId?: number
  label: string
}

export default function App() {
  const [route, navigate] = useRoute()
  const tab = route.view
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [config, setConfig] = useState<ConfigStatus | null>(null)
  const [references, setReferences] = useState<Reference[]>([])
  const [latestRun, setLatestRun] = useState<Run | null>(null)
  const [text, setText] = useState('')
  const [preview, setPreview] = useState<PreviewResult | null>(null)
  const [availableSources, setAvailableSources] = useState<SourceInfo[]>([])
  const [sources, setSources] = useState<string[]>([])
  const [lastBatchIds, setLastBatchIds] = useState<number[]>([])
  const [detail, setDetail] = useState<Detail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [undo, setUndo] = useState<UndoState | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      const [dashboardData, referenceData, configData] = await Promise.all([
        api.dashboard(),
        api.references(),
        api.configStatus(),
      ])
      setStats(dashboardData)
      setReferences(referenceData)
      setConfig(configData)
      if (dashboardData.latest_run?.status === 'RUNNING') {
        setLatestRun(await api.run(dashboardData.latest_run.id))
      } else {
        setLatestRun(dashboardData.latest_run)
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  useEffect(() => {
    let cancelled = false
    api.sources()
      .then((data) => {
        if (cancelled) return
        setAvailableSources(data)
        setSources((current) => current.length
          ? current
          : data.filter((source) => source.default_selected && source.configured).map((source) => source.key))
      })
      .catch((cause) => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Unable to load sources')
      })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (!route.referenceId) {
      setDetail(null)
      return
    }
    let cancelled = false
    api.reference(route.referenceId)
      .then((data) => { if (!cancelled) setDetail(data) })
      .catch(() => { if (!cancelled) navigate({ view: route.view, referenceId: undefined }) })
    return () => { cancelled = true }
  }, [route.referenceId, route.view, navigate])

  useEffect(() => {
    if (latestRun?.status !== 'RUNNING') return
    const timer = window.setInterval(() => void refresh(), 1200)
    return () => window.clearInterval(timer)
  }, [latestRun?.status, latestRun?.id, refresh])

  useEffect(() => {
    if (!detail || latestRun?.status !== 'RUNNING') return
    const timer = window.setInterval(async () => {
      try { setDetail(await api.reference(detail.id)) } catch { /* keep last known detail */ }
    }, 2000)
    return () => window.clearInterval(timer)
  }, [detail?.id, latestRun?.status])

  const toggleSource = (source: string) => {
    const info = availableSources.find((item) => item.key === source)
    if (info && !info.configured) return
    setSources((current) =>
      current.includes(source) ? current.filter((item) => item !== source) : [...current, source],
    )
  }

  const handlePreview = async (): Promise<boolean> => {
    try {
      setError(null)
      setPreview(await api.previewText(text))
      return true
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to preview references')
      return false
    }
  }

  const handleImportText = async (): Promise<boolean> => {
    try {
      setError(null)
      const result = await api.importText(text)
      setLastBatchIds(result.references.map((item) => item.id))
      setNotice(
        `Imported ${result.count} reference${result.count === 1 ? '' : 's'}. ` +
        `Skipped ${result.skipped_duplicates.length} duplicate${result.skipped_duplicates.length === 1 ? '' : 's'}.`,
      )
      await refresh()
      return true
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to import references')
      return false
    }
  }

  const handleImportFile = async (file: File) => {
    try {
      setError(null)
      const result = await api.importFile(file)
      setLastBatchIds(result.references.map((item) => item.id))
      setPreview({
        count: result.count,
        references: result.references.map((item) => ({
          reference_number: item.reference_number ?? null,
          original_citation: item.original_citation,
          title: item.title,
          first_author: item.first_author,
          year: item.year,
          journal: item.journal,
          doi: item.doi,
          needs_review: item.needs_review,
          parse_notes: item.parse_notes ?? [],
        })),
        duplicates: result.skipped_duplicates,
      })
      setNotice(
        `Imported ${result.count} reference${result.count === 1 ? '' : 's'}. ` +
        `Skipped ${result.skipped_duplicates.length} duplicate${result.skipped_duplicates.length === 1 ? '' : 's'}.`,
      )
      await refresh()
      navigate({ view: 'import', step: 2 })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to read file')
    }
  }

  const handleStart = async () => {
    try {
      setError(null)
      const ids = lastBatchIds.length ? lastBatchIds : references.map((reference) => reference.id)
      const run = await api.startRun(ids, sources)
      setLatestRun(run)
      navigate({ view: 'overview' })
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to start verification')
    }
  }

  const handleCancel = async () => {
    if (!latestRun) return
    try {
      await api.cancelRun(latestRun.id)
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to cancel verification')
    }
  }

  const handleSelect = (id: number) => {
    setError(null)
    navigate({ view: 'triage', referenceId: id })
  }

  const handleDecision = async (id: number, source: string | null, candidateId: number | null, decision: string, note: string) => {
    try {
      setError(null)
      const review = await api.createReview(id, {
        source,
        candidate_id: candidateId,
        decision,
        note: note || null,
        reviewer: 'You',
      })
      setUndo({
        reviewIds: [review.id],
        referenceId: id,
        label: `${decision.toLowerCase()} review saved`,
      })
      setDetail(await api.reference(id))
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to save review')
    }
  }

  const handleReRun = async (ids: number[]) => {
    if (!ids.length) return
    try {
      await api.startRun(ids, sources)
      navigate({ view: 'overview' })
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to re-run verification')
    }
  }

  const handleMarkReviewed = async (ids: number[]) => {
    try {
      setError(null)
      const reviewIds: number[] = []
      for (const id of ids) {
        const review = await api.createReview(id, {
          decision: 'ACCEPT',
          note: 'Marked reviewed in bulk',
          reviewer: 'You',
        })
        reviewIds.push(review.id)
      }
      setUndo({ reviewIds, label: `${ids.length} references marked reviewed` })
      await refresh()
      if (detail && ids.includes(detail.id)) setDetail(await api.reference(detail.id))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to mark references reviewed')
    }
  }

  const handleUndo = async () => {
    if (!undo) return
    try {
      setError(null)
      for (const reviewId of undo.reviewIds) {
        await api.deleteReview(reviewId)
      }
      setUndo(null)
      if (undo.referenceId && detail?.id === undo.referenceId) {
        setDetail(await api.reference(undo.referenceId))
      }
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to undo review')
    }
  }

  const tabs: { id: View; label: string; icon: typeof ClipboardList }[] = [
    { id: 'overview', label: 'Overview', icon: ClipboardList },
    { id: 'import', label: 'Import', icon: FilePlus2 },
    { id: 'triage', label: 'Triage', icon: ListChecks },
  ]

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="rounded-lg bg-brand-600 p-2 text-white"><FileText className="h-5 w-5" /></span>
            <div>
              <h1 className="text-base font-semibold text-ink">Reference Checker</h1>
              <p className="text-xs text-subtle">
                {availableSources.length
                  ? `${availableSources.length} source${availableSources.length === 1 ? '' : 's'} registered`
                  : 'Loading sources…'}
              </p>
            </div>
          </div>
          <nav className="flex items-center gap-1 rounded-lg bg-slate-100 p-1" aria-label="Main navigation">
            {tabs.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.id}
                  onClick={() => navigate({
                    view: item.id,
                    referenceId: item.id === 'triage' ? route.referenceId : undefined,
                    step: route.step,
                  })}
                  aria-current={tab === item.id ? 'page' : undefined}
                  className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-brand-600 focus:ring-offset-2 ${
                    tab === item.id ? 'bg-surface text-brand-700 shadow-sm' : 'text-muted hover:text-ink'
                  }`}
                >
                  <Icon className="h-4 w-4" /> {item.label}
                </button>
              )
            })}
          </nav>
          <button
            className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs font-medium text-muted hover:bg-canvas"
            onClick={() => api.exportReport('json')}
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] space-y-6 px-6 py-8">
        {error && (
          <div role="alert" className="rounded-lg border border-danger-200 bg-danger-50 px-4 py-3 text-sm text-danger-700">
            {error}
          </div>
        )}
        {notice && (
          <div role="status" className="rounded-lg border border-ok-700/20 bg-ok-50 px-4 py-3 text-sm text-ok-700">
            {notice}
          </div>
        )}
        {undo && (
          <div role="status" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface px-4 py-3 text-sm text-muted shadow-sm">
            <span><strong className="font-semibold text-ink">Saved.</strong> {undo.label}</span>
            <span className="flex items-center gap-2">
              <button className="btn-secondary px-3 py-1.5 text-xs" onClick={() => void handleUndo()}>
                <RotateCcw className="h-3.5 w-3.5" /> Undo
              </button>
              <button
                className="rounded-md p-1.5 text-subtle hover:bg-canvas"
                aria-label="Dismiss undo message"
                onClick={() => setUndo(null)}
              >
                <X className="h-4 w-4" />
              </button>
            </span>
          </div>
        )}

        {loading && !stats ? (
          <div className="card p-6" aria-busy="true" aria-label="Loading workspace">
            <div className="skeleton h-5 w-48" />
            <div className="skeleton mt-3 h-3 w-80 max-w-full" />
            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {Array.from({ length: 8 }).map((_, index) => (
                <div key={index} className="rounded-xl border border-line p-5">
                  <div className="skeleton h-3 w-24" />
                  <div className="skeleton mt-5 h-8 w-16" />
                </div>
              ))}
            </div>
          </div>
        ) : tab === 'overview' && (
          <>
            <Dashboard
              stats={stats}
              config={config}
              sources={availableSources}
              onOpenTriage={() => navigate({ view: 'triage', referenceId: detail?.id })}
            />
            <ProgressPanel run={latestRun} references={references} />
          </>
        )}

        {!loading && tab === 'import' && (
          <ImportWizard
            text={text}
            setText={setText}
            step={route.step ?? 0}
            onStepChange={(step) => navigate({ view: 'import', step })}
            sources={sources}
            availableSources={availableSources}
            onToggleSource={toggleSource}
            preview={preview}
            onPreview={handlePreview}
            onImportText={handleImportText}
            onImportFile={handleImportFile}
            onStart={handleStart}
            onCancel={handleCancel}
            running={latestRun?.status === 'RUNNING'}
            importedCount={lastBatchIds.length || references.length}
            config={config}
          />
        )}

        {!loading && tab === 'triage' && (
          <TriageWorkbench
            references={references}
            detail={detail}
            availableSources={availableSources}
            onSelect={handleSelect}
            onDecision={handleDecision}
            onReRun={handleReRun}
            onMarkReviewed={handleMarkReviewed}
            onExport={() => api.exportReport('json')}
          />
        )}
      </main>
    </div>
  )
}

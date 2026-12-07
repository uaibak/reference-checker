import { useCallback, useEffect, useState } from 'react'
import { ClipboardList, Download, FilePlus2, FileText, ListChecks } from 'lucide-react'
import { api } from './api'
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

type Tab = 'overview' | 'import' | 'triage'

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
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

  const handlePreview = async () => {
    try {
      setError(null)
      setPreview(await api.previewText(text))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to preview references')
    }
  }

  const handleImportText = async () => {
    try {
      setError(null)
      const result = await api.importText(text)
      setLastBatchIds(result.references.map((item) => item.id))
      setNotice(
        `Imported ${result.count} reference${result.count === 1 ? '' : 's'}. ` +
        `Skipped ${result.skipped_duplicates.length} duplicate${result.skipped_duplicates.length === 1 ? '' : 's'}.`,
      )
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to import references')
    }
  }

  const handleImportFile = async (file: File) => {
    try {
      setError(null)
      const result = await api.importFile(file)
      setLastBatchIds(result.references.map((item) => item.id))
      setNotice(
        `Imported ${result.count} reference${result.count === 1 ? '' : 's'}. ` +
        `Skipped ${result.skipped_duplicates.length} duplicate${result.skipped_duplicates.length === 1 ? '' : 's'}.`,
      )
      await refresh()
      setTab('triage')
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
      setTab('overview')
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

  const handleSelect = async (id: number) => {
    try {
      setError(null)
      setDetail(await api.reference(id))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load reference detail')
    }
  }

  const handleDecision = async (id: number, source: string | null, candidateId: number | null, decision: string, note: string) => {
    try {
      await api.createReview(id, { source, candidate_id: candidateId, decision, note: note || null, reviewer: 'You' })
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
      setTab('overview')
      await refresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to re-run verification')
    }
  }

  const handleMarkReviewed = async (ids: number[]) => {
    try {
      for (const id of ids) {
        await api.createReview(id, { decision: 'ACCEPT', note: 'Marked reviewed in bulk', reviewer: 'You' })
      }
      await refresh()
      if (detail && ids.includes(detail.id)) setDetail(await api.reference(detail.id))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to mark references reviewed')
    }
  }

  const tabs = [
    { id: 'overview' as Tab, label: 'Overview', icon: ClipboardList },
    { id: 'import' as Tab, label: 'Import', icon: FilePlus2 },
    { id: 'triage' as Tab, label: 'Triage', icon: ListChecks },
  ]

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="rounded-lg bg-indigo-600 p-2 text-white"><FileText className="h-5 w-5" /></span>
            <div>
              <h1 className="text-base font-semibold text-slate-900">Reference Checker</h1>
              <p className="text-xs text-slate-500">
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
                  onClick={() => setTab(item.id)}
                  aria-current={tab === item.id ? 'page' : undefined}
                  className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
                    tab === item.id ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className="h-4 w-4" /> {item.label}
                </button>
              )
            })}
          </nav>
          <button
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            onClick={() => api.exportReport('json')}
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] space-y-6 px-6 py-8">
        {error && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}
        {notice && (
          <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        {tab === 'overview' && (
          <>
            <Dashboard stats={stats} config={config} sources={availableSources} onOpenTriage={() => setTab('triage')} />
            <ProgressPanel run={latestRun} references={references} />
          </>
        )}

        {tab === 'import' && (
          <ImportWizard
            text={text}
            setText={setText}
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

        {tab === 'triage' && (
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

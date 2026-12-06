import { useCallback, useEffect, useState } from 'react'
import { Download, FileText, LayoutDashboard, PlayCircle, TableProperties } from 'lucide-react'
import { api } from './api'
import Dashboard from './components/Dashboard'
import InputPanel from './components/InputPanel'
import ProgressPanel from './components/ProgressPanel'
import ReferenceDetail from './components/ReferenceDetail'
import ResultsTable from './components/ResultsTable'
import type { DashboardStats, Reference, ReferenceDetail as Detail, Run } from './types'

type Tab = 'dashboard' | 'verify' | 'results'

export default function App() {
  const [tab, setTab] = useState<Tab>('dashboard')
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [references, setReferences] = useState<Reference[]>([])
  const [latestRun, setLatestRun] = useState<Run | null>(null)
  const [text, setText] = useState('')
  const [sources, setSources] = useState<string[]>(['wsc', 'scholar'])
  const [lastBatchIds, setLastBatchIds] = useState<number[]>([])
  const [detail, setDetail] = useState<Detail | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const [dashboardData, referenceData] = await Promise.all([
        api.dashboard(),
        api.references(),
      ])
      setStats(dashboardData)
      setReferences(referenceData)
      if (dashboardData.latest_run?.status === 'RUNNING') {
        setLatestRun(await api.run(dashboardData.latest_run.id))
      } else {
        setLatestRun(dashboardData.latest_run)
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load data')
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  useEffect(() => {
    if (latestRun?.status !== 'RUNNING') return
    const timer = window.setInterval(() => void refresh(), 1200)
    return () => window.clearInterval(timer)
  }, [latestRun?.status, latestRun?.id, refresh])

  useEffect(() => {
    if (detail && latestRun?.status === 'RUNNING') {
      const timer = window.setInterval(async () => {
        try {
          setDetail(await api.reference(detail.id))
        } catch {
          // keep the last known detail if a refresh fails
        }
      }, 2000)
      return () => window.clearInterval(timer)
    }
  }, [detail?.id, latestRun?.status])

  const toggleSource = (source: string) => {
    setSources((current) =>
      current.includes(source) ? current.filter((item) => item !== source) : [...current, source],
    )
  }

  const handleImport = async (count: number, ids: number[]) => {
    setLastBatchIds(ids)
    setError(null)
    await refresh()
    if (count > 0) setTab('results')
  }

  const handleStart = async () => {
    try {
      setError(null)
      const ids = lastBatchIds.length ? lastBatchIds : references.map((reference) => reference.id)
      const run = await api.startRun(ids, sources)
      setLatestRun(run)
      setTab('dashboard')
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

  const handleInspect = async (id: number) => {
    try {
      setError(null)
      setDetail(await api.reference(id))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to load reference detail')
    }
  }

  const tabs = [
    { id: 'dashboard' as Tab, label: 'Dashboard', icon: LayoutDashboard },
    { id: 'verify' as Tab, label: 'Verify', icon: PlayCircle },
    { id: 'results' as Tab, label: 'Results', icon: TableProperties },
  ]

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className="rounded-lg bg-indigo-600 p-2 text-white">
              <FileText className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-semibold text-slate-900">Reference Checker</h1>
              <p className="text-xs text-slate-500">WSC · Google Scholar</p>
            </div>
          </div>
          <nav className="flex items-center gap-1 rounded-lg bg-slate-100 p-1">
            {tabs.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium transition ${
                    tab === item.id ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className="h-4 w-4" /> {item.label}
                </button>
              )
            })}
          </nav>
          <div className="flex items-center gap-2">
            {(['json', 'csv', 'xlsx'] as const).map((format) => (
              <button
                key={format}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                onClick={() => api.exportReport(format)}
              >
                <Download className="h-3.5 w-3.5" /> {format.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1500px] space-y-6 px-6 py-8">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {tab === 'dashboard' && (
          <>
            <Dashboard stats={stats} onStart={() => setTab('verify')} />
            <ProgressPanel run={latestRun} />
          </>
        )}

        {tab === 'verify' && (
          <InputPanel
            text={text}
            setText={setText}
            sources={sources}
            onToggleSource={toggleSource}
            onImportText={async () => {
              try {
                setError(null)
                const result = await api.importText(text)
                await handleImport(result.count, result.references.map((item) => item.id))
              } catch (cause) {
                setError(cause instanceof Error ? cause.message : 'Unable to parse references')
              }
            }}
            onImportFile={async (file) => {
              try {
                setError(null)
                const result = await api.importFile(file)
                await handleImport(result.count, result.references.map((item) => item.id))
              } catch (cause) {
                setError(cause instanceof Error ? cause.message : 'Unable to read file')
              }
            }}
            onStart={handleStart}
            onCancel={handleCancel}
            running={latestRun?.status === 'RUNNING'}
            importedCount={lastBatchIds.length || references.length}
            error={null}
          />
        )}

        {tab === 'results' && <ResultsTable references={references} onInspect={handleInspect} />}
      </main>

      <ReferenceDetail detail={detail} onClose={() => setDetail(null)} />
    </div>
  )
}

import { useCallback, useEffect, useState } from 'react'

export type View = 'overview' | 'import' | 'triage'

export interface Route {
  view: View
  referenceId?: number
  step?: number
}

const VIEWS: View[] = ['overview', 'import', 'triage']

export function parseRoute(hash: string): Route {
  const raw = hash.replace(/^#\/?/, '')
  const [path, query] = raw.split('?')
  const view = VIEWS.includes(path as View) ? (path as View) : 'overview'
  const params = new URLSearchParams(query ?? '')
  const ref = params.get('ref')
  const rawStep = params.get('step')
  const step = rawStep && /^\d+$/.test(rawStep)
    ? Math.min(2, Math.max(0, Number(rawStep)))
    : undefined
  return {
    view,
    referenceId: ref && /^\d+$/.test(ref) ? Number(ref) : undefined,
    step,
  }
}

export function buildRoute(route: Route): string {
  const params = new URLSearchParams()
  if (route.referenceId) params.set('ref', String(route.referenceId))
  if (route.step !== undefined) params.set('step', String(route.step))
  const query = params.toString()
  return `#/${route.view}${query ? `?${query}` : ''}`
}

export function useRoute(): [Route, (next: Route) => void] {
  const [route, setRoute] = useState<Route>(() => parseRoute(window.location.hash))

  useEffect(() => {
    if (!window.location.hash) {
      window.history.replaceState(null, '', buildRoute(route))
    }
    const onHashChange = () => setRoute(parseRoute(window.location.hash))
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  const navigate = useCallback((next: Route) => {
    const nextHash = buildRoute(next)
    if (window.location.hash !== nextHash) {
      window.location.hash = nextHash
    }
    setRoute(next)
  }, [])

  return [route, navigate]
}

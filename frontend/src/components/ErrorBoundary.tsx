import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle } from 'lucide-react'

interface Props {
  children: ReactNode
}

interface State {
  error: Error | null
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled UI error', error, info)
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas p-6">
        <div className="card max-w-lg p-6">
          <div className="flex items-center gap-3">
            <span className="rounded-lg bg-danger-50 p-2 text-danger-700">
              <AlertTriangle className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-semibold text-ink">Something went wrong</h1>
              <p className="mt-0.5 text-sm text-subtle">The workspace stopped unexpectedly.</p>
            </div>
          </div>
          <pre className="evidence-font mt-4 max-h-40 overflow-auto rounded bg-canvas p-3 text-danger-700">
            {this.state.error.message}
          </pre>
          <button className="btn-primary mt-4" onClick={() => window.location.reload()}>
            Reload workspace
          </button>
        </div>
      </div>
    )
  }
}

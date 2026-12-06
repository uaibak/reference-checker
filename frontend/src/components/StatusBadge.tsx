import { AlertTriangle, Check, CircleSlash, Clock, X } from 'lucide-react'

type Tone = 'green' | 'slate' | 'amber' | 'rose' | 'gray' | 'indigo'

const toneClasses: Record<Tone, string> = {
  green: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  slate: 'bg-slate-100 text-slate-600 ring-1 ring-slate-200',
  amber: 'bg-amber-50 text-amber-800 ring-1 ring-amber-200',
  rose: 'bg-rose-50 text-rose-700 ring-1 ring-rose-200',
  gray: 'bg-slate-50 text-slate-500 ring-1 ring-slate-200',
  indigo: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200',
}

function toneFor(status: string): Tone {
  const value = status.toUpperCase()
  if (value.includes('SEARCH ERROR') || value.includes('INCOMPLETE')) return 'rose'
  if (value.includes('MANUAL') || value.includes('POSSIBLE') || value.includes('PARTIAL')) return 'amber'
  if (value === 'FOUND' || value.includes('VERIFIED')) return 'green'
  if (value.includes('NOT FOUND') || value.includes('NOT LOCATED')) return 'slate'
  if (value === 'NOT SEARCHED' || value === 'PENDING' || value === 'SKIPPED') return 'gray'
  return 'indigo'
}

function iconFor(tone: Tone) {
  if (tone === 'green') return <Check className="h-3 w-3" />
  if (tone === 'amber') return <AlertTriangle className="h-3 w-3" />
  if (tone === 'rose') return <X className="h-3 w-3" />
  if (tone === 'slate') return <CircleSlash className="h-3 w-3" />
  return <Clock className="h-3 w-3" />
}

export default function StatusBadge({ status }: { status: string }) {
  const tone = toneFor(status)
  return (
    <span className={`badge gap-1 ${toneClasses[tone]}`} title={status}>
      {iconFor(tone)}
      <span className="max-w-[190px] truncate">{status}</span>
    </span>
  )
}

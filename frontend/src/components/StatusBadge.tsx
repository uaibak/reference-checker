import { AlertTriangle, Check, CircleSlash, Clock, X } from 'lucide-react'

type Tone = 'green' | 'slate' | 'amber' | 'rose' | 'gray' | 'indigo'

const toneClasses: Record<Tone, string> = {
  green: 'bg-ok-50 text-ok-700 ring-1 ring-ok-700/20',
  slate: 'bg-slate-100 text-muted ring-1 ring-line',
  amber: 'bg-warn-50 text-warn-700 ring-1 ring-warn-700/20',
  rose: 'bg-danger-50 text-danger-700 ring-1 ring-danger-200',
  gray: 'bg-slate-50 text-subtle ring-1 ring-line',
  indigo: 'bg-brand-50 text-brand-700 ring-1 ring-brand-600/20',
}

const friendly: Record<string, string> = {
  FOUND: 'Found',
  'NOT FOUND': 'Not found',
  'POSSIBLE MATCH': 'Likely match',
  'MANUAL REVIEW': 'Needs review',
  'SEARCH ERROR': 'Search failed',
  'NOT SEARCHED': 'Not searched',
  SKIPPED: 'Not run',
  'VERIFIED IN BOTH': 'Verified in both',
  'VERIFIED IN WSC': 'Verified in WSC',
  'VERIFIED IN GOOGLE SCHOLAR': 'Verified in Scholar',
  'VERIFIED IN GOOGLE SCHOLAR; WSC REVIEW': 'Scholar verified · WSC review',
  'VERIFIED IN WSC; SCHOLAR ERROR': 'WSC verified · Scholar failed',
  'VERIFIED IN GOOGLE SCHOLAR; WSC ERROR': 'Scholar verified · WSC failed',
  'VERIFIED IN ALL SELECTED SOURCES': 'Verified in all sources',
  'NOT LOCATED IN EITHER SOURCE': 'Not found in either source',
  'NOT LOCATED IN SEARCHED SOURCE': 'Not found in searched source',
  'NOT LOCATED IN SELECTED SOURCES': 'Not found in selected sources',
  'VERIFICATION INCOMPLETE': 'Incomplete',
  'MANUAL REVIEW REQUIRED': 'Needs review',
  'PARTIALLY VERIFIED': 'Partially verified',
  PENDING: 'Pending',
  RUNNING: 'Running',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
  ACCEPT: 'Accepted',
  REJECT: 'Rejected',
  UNCERTAIN: 'Uncertain',
}

function toneFor(status: string): Tone {
  const value = status.toUpperCase()
  if (value.includes('SEARCH ERROR') || value.includes('INCOMPLETE') || value.includes('ERROR')) return 'rose'
  if (value.includes('MANUAL') || value.includes('POSSIBLE') || value.includes('PARTIAL') || value === 'UNCERTAIN') return 'amber'
  if (value === 'FOUND' || value.includes('VERIFIED') || value === 'ACCEPT' || value === 'COMPLETED') return 'green'
  if (value.includes('NOT FOUND') || value.includes('NOT LOCATED') || value === 'REJECT') return 'slate'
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

function friendlyLabel(status: string): string {
  const upper = status.toUpperCase()
  if (friendly[upper]) return friendly[upper]
  const count = upper.match(/^VERIFIED IN (\d+) SOURCES$/)
  if (count) return `Verified in ${count[1]} sources`
  const single = upper.match(/^VERIFIED IN ([A-Z ]+)$/)
  if (single) {
    const name = single[1].toLowerCase().replace(/\b\w/g, (letter) => letter.toUpperCase())
    return `Verified in ${name}`
  }
  return status
}

export default function StatusBadge({ status, compact = false }: { status: string; compact?: boolean }) {
  const tone = toneFor(status)
  const label = friendlyLabel(status)
  return (
    <span className={`badge gap-1 ${toneClasses[tone]}`} title={`${status} — ${label}`}>
      {iconFor(tone)}
      <span className={compact ? 'max-w-[120px] truncate' : 'max-w-[190px] truncate'}>{label}</span>
    </span>
  )
}

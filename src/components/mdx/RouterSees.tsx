import { useEffect, useState } from 'react'
import RequestRow, { QUESTIONS, type RequestView } from './RequestRow'

// The router-sees figure, interactive: the rows of router-sees.csv (written by the bench's
// charts/concepts.py, the same table the static PNG is drawn from). Until the table loads, and without
// JavaScript, the static image stands in. Tap or hover a row for all nine answers.

const BASE = '/blog/auto-mode-on-modelplane/router-sees'

function parseCsv(text: string): Record<string, string>[] {
  const rows: string[][] = []
  let row: string[] = [], cell = '', quoted = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ }
      else if (c === '"') quoted = false
      else cell += c
    } else if (c === '"') quoted = true
    else if (c === ',') { row.push(cell); cell = '' }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++
      row.push(cell); cell = ''
      if (row.some((v) => v !== '')) rows.push(row)
      row = []
    } else cell += c
  }
  if (cell || row.length) { row.push(cell); rows.push(row) }
  const [head, ...body] = rows
  return body.map((r) => Object.fromEntries(head.map((h, j) => [h, r[j] ?? ''])))
}

export function toRequests(rows: Record<string, string>[]): RequestView[] {
  const byId = new Map<string, RequestView & { order: number }>()
  for (const x of rows) {
    const r = byId.get(x.id) ?? { id: x.id, request: x.request, threshold: Number(x.threshold), drivers: x.drivers,
                                  models: [], order: Number(x.order) }
    r.models.push({ model: x.model, pFrontier: Number(x.p_frontier), route: x.route === 'Opus' ? 'Opus' : 'MiMo',
                    answers: Object.fromEntries(QUESTIONS.map(([q]) => [q, Number(x[q])])) })
    byId.set(x.id, r)
  }
  return [...byId.values()].sort((a, b) => a.order - b.order)
}

interface Props {
  alt: string
}

export default function RouterSees({ alt }: Props) {
  const [requests, setRequests] = useState<RequestView[] | null>(null)
  const [open, setOpen] = useState<string | null>(null)
  useEffect(() => {
    fetch(`${BASE}.csv`)
      .then((r) => (r.ok ? r.text() : Promise.reject(r.status)))
      .then((t) => setRequests(toRequests(parseCsv(t))))
      .catch(() => setRequests(null))
  }, [])
  if (!requests) return <img src={`${BASE}.png`} alt={alt} width={1080} height={2660} style={{ width: '100%', height: 'auto' }} />
  return (
    <figure className="rs" aria-label={alt}>
      <p className="rs-title">Small, exact requests go to the cheap model; multi-step ones go to Opus</p>
      <p className="rs-sub">
        Each decision model&rsquo;s probability that a request needs a frontier model, against the {requests[0].threshold}{' '}
        threshold, and the model it routed to. Tap a request for all nine answers.
      </p>
      <ol className="rs-list" onMouseLeave={() => setOpen(null)}>
        {requests.map((r) => (
          <RequestRow key={r.id} r={r} open={open === r.id} onHover={() => setOpen(r.id)}
                      onToggle={() => setOpen(open === r.id ? null : r.id)} />
        ))}
      </ol>
      <figcaption className="rs-source">Source: our smoke test: ten example requests, written before any were run, sent with model: auto.</figcaption>
    </figure>
  )
}

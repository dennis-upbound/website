// One example request as the auto router sees it: the request, each decision model's P(frontier) against
// the threshold with the route it picked, and, when open, the nine questions' answers. Used by RouterSees
// and meant for reuse wherever the post shows an example request (one label, one colour code everywhere).

export const QUESTIONS: [string, string][] = [
  ['steps', 'several steps'],
  ['exact', 'exact result'],
  ['code', 'writes code'],
  ['multi_place', 'several places'],
  ['specialist', 'specialist'],
  ['constraints', 'constraints'],
  ['long_context', 'long context'],
  ['underspecified', 'underspecified'],
  ['expert_time', 'over ten minutes'],
]

export interface ModelView {
  model: string // the post's name, e.g. "karpo 4B"
  pFrontier: number
  route: 'MiMo' | 'Opus'
  answers: Record<string, number> // question id -> P(yes)
}

export interface RequestView {
  id: string
  request: string
  threshold: number
  drivers: string
  models: ModelView[]
}

// The same words the static chart and verify use: yes from 0.67, unsure from 0.33.
export function answerWord(p: number): 'yes' | 'unsure' | 'no' {
  return p >= 0.67 ? 'yes' : p >= 0.33 ? 'unsure' : 'no'
}

export function disagree(r: RequestView): boolean {
  return new Set(r.models.map((m) => m.route)).size > 1
}

interface Props {
  r: RequestView
  open: boolean
  onToggle: () => void
  onHover?: () => void
}

export default function RequestRow({ r, open, onToggle, onHover }: Props) {
  const split = disagree(r)
  return (
    <li className={`rs-row${split ? ' rs-split' : ''}${open ? ' rs-open' : ''}`} onMouseEnter={onHover}>
      <button type="button" className="rs-head" aria-expanded={open} onClick={onToggle}>
        <span className="rs-text">
          <span className="rs-request">{r.request}</span>
          {split && <span className="rs-callout">the two models disagree</span>}
          <span className="rs-drivers">{r.drivers || 'no question leans yes'}</span>
        </span>
        <span className="rs-models">
          {r.models.map((m) => (
            <span className="rs-model" key={m.model}>
              <span className="rs-name">{m.model.split(/[ -]/)[0]}</span>
              <span className="rs-track" title={`${m.model}: P(frontier) ${m.pFrontier.toFixed(2)}`}>
                <span className={`rs-fill rs-${m.route}`} style={{ width: `${Math.max(m.pFrontier * 100, 1.5)}%` }} />
                <span className="rs-threshold" style={{ left: `${r.threshold * 100}%` }} />
              </span>
              <span className={`rs-chip rs-${m.route}`}>{m.route}</span>
            </span>
          ))}
        </span>
      </button>
      {open && (
        <div className="rs-detail">
          {r.models.map((m) => (
            <div className="rs-answers" key={m.model}>
              <div className="rs-answers-title">{m.model}</div>
              {QUESTIONS.map(([q, label]) => (
                <div className="rs-answer" key={q}>
                  <span className="rs-q">{label}</span>
                  <span className="rs-mini">
                    <span style={{ width: `${(m.answers[q] ?? 0) * 100}%` }} />
                  </span>
                  <span className={`rs-word rs-${answerWord(m.answers[q] ?? 0)}`}>{answerWord(m.answers[q] ?? 0)}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </li>
  )
}

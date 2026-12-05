import { focusRing, hint, rowHover, selectedRow } from '../../../shared/controls'
import { answerTypeLabel, problemsLabel, whenLabel } from '../labels'
import type { BankProblem } from '../types'

type Props = { problems: BankProblem[]; selectedId: string; onSelect: (id: string) => void }

const row = `w-full cursor-pointer rounded-xl px-3 py-2.5 text-left ${focusRing}`

/** The topic's bank problems, newest first: the start of the statement, then what kind of answer it
 *  takes, whether it has a figure (and whether the figure check still failed), whether the checks left it
 *  for review, and when it was made. */
export function BankList({ problems, selectedId, onSelect }: Props) {
  return (
    <div className="overflow-y-auto border-r border-line p-2 max-sm:border-r-0 max-sm:group-data-[detail=true]/bank:hidden">
      <p className={`${hint} px-3 pt-1 pb-2`}>{problemsLabel(problems.length)} · nejnovější první</p>
      <ul>
        {problems.map((p) => (
          <li key={p.id}>
            <button
              type="button"
              className={`${row} ${p.id === selectedId ? selectedRow : rowHover}`}
              data-problem-id={p.id}
              aria-current={p.id === selectedId}
              onClick={() => onSelect(p.id)}
            >
              <span className="line-clamp-2">{p.statement.replaceAll('*', '')}</span>
              <span className={`${hint} mt-0.5 block`}>
                {answerTypeLabel(p)}
                {p.figure && ' · obrázek'}
                {p.figure_issues?.length ? <span className="text-error"> nesedí</span> : null}
                {p.status === 'review' ? <span className="text-error"> · ke kontrole</span> : null} ·{' '}
                {whenLabel(p.created_at)}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

import { button, focusRing, hint } from '../../../shared/controls'
import type { Answered, Problem } from '../types'

type Props = {
  problems: Problem[]
  answers: Record<number, Answered>
  onOpen: (index: number) => void
  onRestart: () => void
  onNew: () => void
}

/** The end of a quiz: how many were right, and every problem with its result, to go back to. */
export function Summary({ problems, answers, onOpen, onRestart, onNew }: Props) {
  const right = problems.filter((_, i) => answers[i]?.correct).length
  return (
    <div>
      <p className="text-title font-semibold tabular-nums">
        {right} z {problems.length}
      </p>
      <p className={hint}>správně</p>
      <ol className="-mx-3 mt-6 flex flex-col">
        {problems.map((p, i) => {
          const a = answers[i]
          return (
            <li key={i}>
              <button
                type="button"
                className={`flex w-full cursor-pointer gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-tint ${focusRing}`}
                onClick={() => onOpen(i)}
              >
                <span className="w-5 flex-none text-muted tabular-nums">{i + 1}.</span>
                <span className="line-clamp-2 min-w-0 flex-1">{p.statement}</span>
                <span className={`flex-none ${!a ? 'text-faint' : a.correct ? 'text-correct' : 'text-error'}`}>
                  {!a ? 'bez odpovědi' : a.correct ? 'správně' : 'špatně'}
                </span>
              </button>
            </li>
          )
        })}
      </ol>
      <div className="mt-6 flex gap-2">
        <button type="button" className={button} onClick={onRestart}>
          Zkusit znovu
        </button>
        <button type="button" className={button} onClick={onNew}>
          Jiný kvíz
        </button>
      </div>
    </div>
  )
}

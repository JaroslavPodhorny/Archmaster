import { useEffect, useRef, useState } from 'react'
import { button, focusRing, hint, iconButton, linkQuiet } from '../../../shared/controls'
import { Figure } from '../../../shared/Figure'
import { RichText } from '../../../shared/RichText'
import { ChevronIcon } from '../../../shared/icons'
import { checkAnswer } from '../api'
import type { Answered, Problem } from '../types'

const LETTERS = 'ABCDE'

/** How the quiz shows a problem's figure: the app's look, labels a touch larger than the body text, so
 *  they read with the large problem statement above them. The figure draws its own frame, with its
 *  starting text inside, as the tests do. */
const QUIZ_FIGURE = { textScale: 1.05 }

type Props = {
  problem: Problem
  quizId: string
  number: number
  total: number
  answered?: Answered
  student: string
  onAnswered: (a: Answered) => void
  onPrevious: () => void
  onNext: () => void
}

/** One problem of a quiz: the statement, a hint on request, the options or an answer field, and once
 *  answered whether it was right, why, and the worked solution on request. */
export function ProblemCard({ problem, quizId, number, total, answered, student, onAnswered, onPrevious, onNext }: Props) {
  const [hintShown, setHintShown] = useState(answered?.hintUsed ?? false)
  const [solutionShown, setSolutionShown] = useState(false)
  const [typed, setTyped] = useState('')
  const [checking, setChecking] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  const started = useRef(0)
  useEffect(() => {
    started.current = Date.now()
  }, [])

  // Left and right arrows step through the quiz, unless the student is typing an answer.
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key === 'ArrowLeft' && number > 1) onPrevious()
      if (e.key === 'ArrowRight') onNext()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [number, onPrevious, onNext])

  async function answer(value: string) {
    if (answered || checking || !value.trim()) return
    setChecking(true)
    setFailed(null)
    try {
      const seconds = Math.round((Date.now() - started.current) / 1000)
      const result = await checkAnswer(problem.id, quizId, value, { student, hintUsed: hintShown, seconds })
      onAnswered({ answer: value, correct: result.correct, hintUsed: hintShown })
    } catch (e) {
      setFailed((e as Error).message)
    } finally {
      setChecking(false)
    }
  }

  // As in the tests, a figure with a starting text comes first and the question follows it.
  const statement = (
    <p className="pt-1.5 text-title leading-snug whitespace-pre-line">
      <RichText text={problem.statement} />
    </p>
  )
  const figure = problem.figure?.panels?.length ? <Figure figure={problem.figure} {...QUIZ_FIGURE} /> : null
  const boxFirst = !!figure && !!problem.figure?.text?.length

  return (
    <article>
      <div className="flex items-start gap-4">
        <div className="min-w-0 flex-1">{boxFirst ? figure : statement}</div>
        <div className="flex flex-none items-center gap-1">
          <button type="button" className={iconButton} aria-label="Předchozí úloha (←)" title="Předchozí úloha (←)"
            disabled={number === 1} onClick={onPrevious}>
            <ChevronIcon direction="left" />
          </button>
          <span className="px-1 text-muted tabular-nums whitespace-nowrap">{number} z {total}</span>
          <button type="button" className={iconButton} aria-label="Další úloha (→)" title="Další úloha (→)" onClick={onNext}>
            <ChevronIcon direction="right" />
          </button>
        </div>
      </div>

      {boxFirst ? <div className="mt-4">{statement}</div> : figure && <div className="mt-4">{figure}</div>}

      <div className="mt-4">
        {hintShown ? (
          <p className="rounded-xl bg-tint px-4 py-3 text-muted"><RichText text={problem.hint} /></p>
        ) : (
          !answered && (
            <button type="button" className={linkQuiet} onClick={() => setHintShown(true)}>
              Zobrazit nápovědu
            </button>
          )
        )}
      </div>

      {problem.answer_type === 'choice' && problem.options ? (
        <ol className="mt-6 flex flex-col gap-2">
          {problem.options.map((option, i) => {
            const letter = LETTERS[i]
            const isAnswer = problem.answer.trim().toUpperCase().startsWith(letter)
            const chosen = answered?.answer === letter
            const circle = !answered
              ? 'border border-edge'
              : isAnswer
                ? 'bg-correct text-page'
                : chosen
                  ? 'bg-error text-page'
                  : 'border border-line text-faint'
            const show = answered && (isAnswer || chosen)
            return (
              <li key={letter}>
                <button
                  type="button"
                  disabled={!!answered || checking}
                  onClick={() => answer(letter)}
                  className={`flex w-full items-start gap-4 rounded-xl px-3 py-2.5 text-left ${focusRing} ${
                    answered ? 'cursor-default' : 'cursor-pointer hover:bg-tint'
                  }`}
                >
                  <span className={`grid size-9 flex-none place-items-center rounded-full font-medium ${circle}`}>
                    {letter}
                  </span>
                  <span className="min-w-0 pt-1.5">
                    <span className={answered && !show ? 'text-faint' : ''}><RichText text={option.text} /></span>
                    {show && <span className="mt-1 block text-muted"><RichText text={option.why} /></span>}
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      ) : (
        <form
          className="mt-6 flex flex-wrap items-center gap-3"
          onSubmit={(e) => {
            e.preventDefault()
            answer(typed)
          }}
        >
          <input
            className={`h-10 w-60 max-w-full rounded-full border border-edge bg-page px-4 placeholder:text-faint ${focusRing}`}
            placeholder="Tvoje odpověď"
            value={answered ? answered.answer : typed}
            disabled={!!answered}
            onChange={(e) => setTyped(e.target.value)}
            aria-label="Tvoje odpověď"
          />
          {!answered && (
            <button type="submit" className={button} disabled={checking || !typed.trim()}>
              Odpovědět
            </button>
          )}
          {answered && (
            <p className={answered.correct ? 'text-correct' : 'text-error'}>
              {answered.correct ? 'Správně.' : `Špatně. Správná odpověď: ${problem.answer}`}
            </p>
          )}
        </form>
      )}

      {failed && <p className="mt-3 text-error">Odpověď se nepodařilo ověřit: {failed}</p>}

      {answered && (
        <div className="mt-6 border-t border-line pt-5">
          <p><RichText text={problem.short_explanation} /></p>
          {solutionShown ? (
            <p className="mt-4 whitespace-pre-line"><RichText text={problem.worked_solution} /></p>
          ) : (
            <button type="button" className={`${linkQuiet} mt-2`} onClick={() => setSolutionShown(true)}>
              Zobrazit celé řešení
            </button>
          )}
        </div>
      )}

      <div className="mt-8 flex items-center justify-between gap-4">
        <p className={hint}>{answered ? '' : 'Vyber odpověď, nebo pokračuj bez ní.'}</p>
        <button type="button" className={button} onClick={onNext}>
          {number === total ? 'Výsledek' : 'Další'}
        </button>
      </div>
    </article>
  )
}

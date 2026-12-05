import type { ReactNode } from 'react'
import { button, hint, iconButton } from '../../../shared/controls'
import { Figure } from '../../../shared/Figure'
import { ChevronIcon } from '../../../shared/icons'
import { RichText } from '../../../shared/RichText'
import { Section } from '../../../shared/Section'
import { whenLabel } from '../labels'
import type { BankProblem, Topic } from '../types'

const LETTERS = 'ABCDE'

type Props = {
  problem: BankProblem
  topics: Topic[]
  onPrevious: (() => void) | null
  onNext: (() => void) | null
  onBack: () => void
}

function Text({ children }: { children: string }): ReactNode {
  return (
    <p className="whitespace-pre-line">
      <RichText text={children} />
    </p>
  )
}

/** A bank problem for review: first as the student sees it (the figure box with its starting text, the
 *  statement, the options), then everything at once: the answer, the hint, the short explanation, the
 *  worked solution, what the figure check found, and where the problem comes from. */
export function BankProblemDetail({ problem, topics, onPrevious, onNext, onBack }: Props) {
  const figure = problem.figure?.panels?.length ? <Figure figure={problem.figure} textScale={1.05} /> : null
  const boxFirst = !!figure && !!problem.figure?.text?.length
  const statement = (
    <p className="text-title leading-snug whitespace-pre-line">
      <RichText text={problem.statement} />
    </p>
  )
  const topicNames = problem.topics.map((id) => topics.find((t) => t.id === id)?.name ?? id).join(', ')
  const isChoice = problem.answer_type === 'choice' && problem.options

  return (
    <article className="overflow-y-auto px-8 pt-5.5 pb-10 max-sm:px-4 max-sm:group-data-[detail=false]/bank:hidden">
      <div className="mx-auto max-w-180">
        <header className="mb-4 flex items-center gap-3">
          <button type="button" className={`${button} sm:hidden`} onClick={onBack}>
            Zpět na seznam
          </button>
          <div className="ml-auto flex gap-1">
            <button type="button" className={iconButton} onClick={onPrevious ?? undefined} disabled={!onPrevious}
              aria-label="Předchozí úloha" title="Předchozí úloha (šipka nahoru)">
              <ChevronIcon direction="up" />
            </button>
            <button type="button" className={iconButton} onClick={onNext ?? undefined} disabled={!onNext}
              aria-label="Další úloha" title="Další úloha (šipka dolů)">
              <ChevronIcon direction="down" />
            </button>
          </div>
        </header>

        {boxFirst ? figure : statement}
        {(boxFirst || figure) && <div className="mt-4">{boxFirst ? statement : figure}</div>}

        {isChoice && (
          <ol className="mt-5 flex flex-col gap-3">
            {problem.options!.map((option, i) => {
              const letter = LETTERS[i]
              const right = problem.answer.trim().toUpperCase().startsWith(letter)
              return (
                <li key={letter} className="flex items-start gap-4">
                  <span
                    className={`grid size-9 flex-none place-items-center rounded-full font-medium ${
                      right ? 'bg-correct text-page' : 'border border-edge'
                    }`}
                  >
                    {letter}
                  </span>
                  <span className="min-w-0 pt-1.5">
                    <RichText text={option.text} />
                    <span className="mt-0.5 block text-muted">
                      <RichText text={option.why} />
                    </span>
                  </span>
                </li>
              )
            })}
          </ol>
        )}

        <Section title="Odpověď">
          <p>{isChoice ? `${problem.answer} · ${problem.options![LETTERS.indexOf(problem.answer.trim().toUpperCase()[0])]?.text ?? ''}` : problem.answer}</p>
        </Section>
        {problem.hint && (
          <Section title="Nápověda">
            <Text>{problem.hint}</Text>
          </Section>
        )}
        <Section title="Krátké vysvětlení">
          <Text>{problem.short_explanation}</Text>
        </Section>
        <Section title="Řešení">
          <Text>{problem.worked_solution}</Text>
        </Section>
        {problem.figure_issues?.length ? (
          <Section title="Obrázek nesedí" aside="co kontrola obrázku našla i po opravě">
            <ul className="list-disc pl-5 text-error">
              {problem.figure_issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          </Section>
        ) : null}
        {problem.status === 'review' ? (
          <Section title="Ke kontrole" aside={problem.rewritten ? 'co kontroly našly i po přepsání' : 'co kontroly našly'}>
            <ul className="list-disc pl-5 text-error">
              {(problem.review_reasons ?? []).map((r, i) => (
                <li key={i}>{r.message}</li>
              ))}
            </ul>
          </Section>
        ) : null}
        <p className={`${hint} mt-6 border-t border-line pt-5`}>
          Témata: {topicNames} · napsal {problem.model ?? 'neznámý model'} · {whenLabel(problem.created_at, true)}
        </p>
      </div>
    </article>
  )
}

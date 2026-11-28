import { errorMessage, message } from '../../shared/controls'
import { Loading } from '../../shared/Loading'
import { ProblemCard } from './components/ProblemCard'
import { QuizBar } from './components/QuizBar'
import { SavedList } from './components/SavedList'
import { Summary } from './components/Summary'
import { useQuiz } from './useQuiz'

/** A quiz on one topic of the M9 map, made by the AI: one problem at a time, a hint on request, and after
 *  answering whether it was right and why. The bar stays on top, the quiz scrolls below it. */
export function QuizPage() {
  const state = useQuiz()
  const { quiz, index, total, answers, go, generating, error } = state
  const topicName = state.topics.find((t) => t.id === state.topic)?.name ?? ''

  let body
  if (generating) {
    body = <p className={message}>Vytvářím kvíz na téma {topicName}… obvykle to trvá minutu až dvě.</p>
  } else if (!quiz) {
    body = state.quizIdInAddress ? <Loading /> : <SavedList saved={state.saved} onOpen={(id) => go(id)} />
  } else if (index >= total) {
    body = (
      <Summary
        problems={quiz.problems}
        answers={answers}
        onOpen={(i) => go(quiz.id, i + 1)}
        onRestart={state.restart}
        onNew={() => go(null)}
      />
    )
  } else {
    body = (
      <ProblemCard
        key={`${quiz.id}-${index}`}
        problem={quiz.problems[index]}
        number={index + 1}
        total={total}
        answered={answers[index]}
        student={state.student}
        onAnswered={(a) => state.record(index, a)}
        onPrevious={() => go(quiz.id, index)}
        onNext={() => go(quiz.id, index + 2)}
      />
    )
  }

  return (
    <div className="flex h-full flex-col">
      <title>{quiz ? `Kvíz ${index + 1 <= total ? `${index + 1} z ${total}` : '– výsledek'} – ArchMaster` : 'Kvíz – ArchMaster'}</title>
      <QuizBar state={state} />
      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-180 px-6 pt-8 pb-12 max-sm:px-4">
          {error && <p className={errorMessage}>Něco se nepovedlo: {error}</p>}
          {body}
        </div>
      </div>
    </div>
  )
}

import { focusRing, hint, message } from '../../../shared/controls'
import type { SavedQuiz } from '../types'

function when(created: string): string {
  const d = new Date(created)
  return `${d.getDate()}. ${d.getMonth() + 1}. ${d.getFullYear()}, ${d.toTimeString().slice(0, 5)}`
}

const KIND = { bank: 'z banky', generated: 'vygenerovaný' }

function problems(n: number): string {
  return n === 1 ? '1 úloha' : n < 5 ? `${n} úlohy` : `${n} úloh`
}

/** The start of the page: what to do, and the quizzes made before, newest first. */
export function SavedList({ saved, onOpen }: { saved: SavedQuiz[]; onOpen: (id: string) => void }) {
  return (
    <div>
      <h1 className="text-title font-semibold">Kvíz</h1>
      <p className="mt-1 text-muted">
        Vyber nahoře téma a sestav kvíz z banky úloh, nebo si nech od AI vygenerovat nový (trvá to asi minutu). Nebo otevři některý z dřívějších.
      </p>
      <h2 className="mt-8 mb-2 font-semibold">Uložené kvízy</h2>
      {saved.length === 0 ? (
        <p className={message}>Zatím žádné.</p>
      ) : (
        <ul className="-mx-3 flex flex-col">
          {saved.map((q) => (
            <li key={q.id}>
              <button
                type="button"
                className={`w-full cursor-pointer rounded-xl px-3 py-2.5 text-left hover:bg-tint ${focusRing}`}
                onClick={() => onOpen(q.id)}
              >
                <span className="block">{q.topic}</span>
                <span className={hint}>
                  {KIND[q.kind]} · {problems(q.count)} · {when(q.created_at)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

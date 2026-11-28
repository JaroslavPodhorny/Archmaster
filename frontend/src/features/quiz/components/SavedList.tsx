import { focusRing, hint, message } from '../../../shared/controls'
import type { SavedQuiz } from '../types'

function when(created: string): string {
  const m = created.match(/^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/)
  return m ? `${Number(m[3])}. ${Number(m[2])}. ${m[1]}, ${m[4]}:${m[5]}` : created
}

function problems(n: number): string {
  return n === 1 ? '1 úloha' : n < 5 ? `${n} úlohy` : `${n} úloh`
}

/** The start of the page: what to do, and the quizzes made before, newest first. */
export function SavedList({ saved, onOpen }: { saved: SavedQuiz[]; onOpen: (id: string) => void }) {
  return (
    <div>
      <h1 className="text-title font-semibold">Kvíz</h1>
      <p className="mt-1 text-muted">
        Vyber nahoře téma a nech si vytvořit nový kvíz (trvá to asi minutu), nebo otevři některý z dřívějších.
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
                  {problems(q.count)} · {when(q.created)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

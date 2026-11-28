import { button, focusRing, linkQuiet } from '../../../shared/controls'
import { SidebarButton } from '../../../shared/SidebarButton'
import type { QuizState } from '../useQuiz'

const AREAS = ['Číslo a proměnná', 'Závislosti a data', 'Geometrie', 'Nestandardní úlohy']
const select = `h-9 max-w-60 cursor-pointer rounded-full border border-edge bg-page px-3 ${focusRing}`

/** Choosing a topic and making a new quiz; the student's name when progress is saved. */
export function QuizBar({ state }: { state: QuizState }) {
  const { topics, topic, setTopic, count, setCount, generating, generate, database, student, setStudent, quiz, go } =
    state
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-line px-6 pt-3.5 pb-3">
      <div className="flex min-h-10 flex-wrap items-center gap-2">
        <SidebarButton />
        <select className={select} value={topic} onChange={(e) => setTopic(e.target.value)} aria-label="Téma">
          {AREAS.map((area, i) => (
            <optgroup key={area} label={area}>
              {topics
                .filter((t) => t.area === i + 1)
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
        <select className={select} value={count} onChange={(e) => setCount(Number(e.target.value))} aria-label="Počet úloh">
          {[3, 5, 10].map((n) => (
            <option key={n} value={n}>
              {n} úloh
            </option>
          ))}
        </select>
        <button type="button" className={button} disabled={generating || !topics.length} onClick={generate}>
          {generating ? 'Vytvářím…' : 'Vytvořit kvíz'}
        </button>
      </div>
      <div className="flex items-center gap-4">
        {quiz && (
          <button type="button" className={linkQuiet} onClick={() => go(null)}>
            Uložené kvízy
          </button>
        )}
        {database && (
          <input
            className={`h-9 w-40 rounded-full border border-edge bg-page px-3.5 placeholder:text-faint ${focusRing}`}
            placeholder="Tvoje jméno"
            value={student}
            onChange={(e) => setStudent(e.target.value)}
            aria-label="Jméno, pod kterým se ukládá pokrok"
            title="Pod tímto jménem se ukládají tvoje odpovědi"
          />
        )}
      </div>
    </div>
  )
}

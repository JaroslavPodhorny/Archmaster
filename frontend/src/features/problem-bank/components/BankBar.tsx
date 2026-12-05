import { button, focusRing, hint } from '../../../shared/controls'
import { SidebarButton } from '../../../shared/SidebarButton'
import { problemsLabel } from '../labels'
import type { BankState } from '../useBank'

const AREAS = ['Číslo a proměnná', 'Závislosti a data', 'Geometrie', 'Nestandardní úlohy']
const select = `h-9 max-w-full cursor-pointer rounded-full border border-edge bg-page px-3 ${focusRing}`

/** The topic whose problems are listed, and generating new ones into the bank. */
export function BankBar({ state }: { state: BankState }) {
  const { topics, topic, setTopic, count, setCount, generating, generate, database } = state
  const generatingName = topics.find((t) => t.id === generating?.topic)?.name
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-line px-6 pt-3.5 pb-3 max-sm:px-4">
      <SidebarButton />
      <select className={select} value={topic} onChange={(e) => setTopic(e.target.value)} aria-label="Téma">
        {AREAS.map((area, i) => (
          <optgroup key={area} label={area}>
            {topics
              .filter((t) => t.area === i + 1)
              .map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} · {t.count} v pořádku{t.review ? ` · ${t.review} ke kontrole` : ''}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
      <select
        className={select}
        value={count}
        onChange={(e) => setCount(Number(e.target.value))}
        aria-label="Kolik úloh vygenerovat"
      >
        {[1, 3, 5, 10].map((n) => (
          <option key={n} value={n}>
            {problemsLabel(n)}
          </option>
        ))}
      </select>
      <button
        type="button"
        className={button}
        disabled={!!generating || !database || !topics.length}
        onClick={generate}
        title="AI napíše nové úlohy na toto téma a uloží je do banky (trvá to minutu až dvě)"
      >
        Vygenerovat do banky
      </button>
      {generating && (
        <span className={`${hint} ml-1`}>
          Generuji {problemsLabel(generating.count)} na téma {generatingName}…
        </span>
      )}
    </div>
  )
}

import { useEffect, useState } from 'react'
import { errorMessage, message } from '../../shared/controls'
import { Loading } from '../../shared/Loading'
import { BankBar } from './components/BankBar'
import { BankList } from './components/BankList'
import { BankProblemDetail } from './components/BankProblemDetail'
import { useBank } from './useBank'

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && ['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName)
}

/** The problem bank: generate problems on a topic into the bank and read every one of them in full.
 *  The bar stays on top; the list and the open problem scroll on their own below it. On narrow screens
 *  the list and the problem take turns (data-detail). */
export function BankPage() {
  const state = useBank()
  const { problems, problem, index, database, error, select } = state
  const [detailOpen, setDetailOpen] = useState(false)
  const topicName = state.topics.find((t) => t.id === state.topic)?.name ?? ''

  function open(id: string) {
    select(id)
    setDetailOpen(true)
    document.querySelector(`[data-problem-id="${id}"]`)?.scrollIntoView({ block: 'nearest' })
  }
  const previous = problems && index > 0 ? () => open(problems[index - 1].id) : null
  const next = problems && index < problems.length - 1 ? () => open(problems[index + 1].id) : null

  // Arrow keys walk through the list unless the user is in a field.
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (isTyping(e.target) || e.metaKey || e.ctrlKey || e.altKey) return
      const step = e.key === 'ArrowDown' ? next : e.key === 'ArrowUp' ? previous : null
      if (!step) return
      e.preventDefault()
      step()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  })

  let body
  if (database === false) {
    body = (
      <p className={message}>
        Databáze není připojená. Banka úloh je v ní: vlož DATABASE_URL do backend/.env (vzor je
        v backend/.env.example) a spusť try_bank.py migrate.
      </p>
    )
  } else if (!problems) {
    body = error ? null : <Loading />
  } else if (!problem) {
    body = (
      <p className={message}>
        Na téma {topicName} zatím v bance nic není. Vyber nahoře, kolik úloh chceš, a nech je vygenerovat.
      </p>
    )
  } else {
    body = (
      <div className="grid min-h-0 flex-1 grid-cols-[clamp(250px,32%,380px)_minmax(0,1fr)] max-sm:grid-cols-1">
        <BankList problems={problems} selectedId={problem.id} onSelect={open} />
        <BankProblemDetail
          key={problem.id}
          problem={problem}
          topics={state.topics}
          onPrevious={previous}
          onNext={next}
          onBack={() => setDetailOpen(false)}
        />
      </div>
    )
  }

  return (
    <div className="group/bank flex h-full flex-col" data-detail={detailOpen}>
      <title>{topicName ? `${topicName} – Banka úloh` : 'Banka úloh – ArchMaster'}</title>
      <BankBar state={state} />
      {error && <p className={errorMessage}>Něco se nepovedlo: {error}</p>}
      {body}
    </div>
  )
}

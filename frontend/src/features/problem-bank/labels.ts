import type { BankProblem } from './types'

const ANSWER_TYPES = { number: 'číslo', expression: 'výraz', text: 'text', choice: 'výběr A–E' }

export function answerTypeLabel(problem: BankProblem): string {
  return ANSWER_TYPES[problem.answer_type]
}

export function problemsLabel(n: number): string {
  return n === 1 ? '1 úloha' : n >= 2 && n <= 4 ? `${n} úlohy` : `${n} úloh`
}

/** '5. 12. 10:48' this year, with the year otherwise. */
export function whenLabel(iso: string, withYear = false): string {
  const d = new Date(iso)
  const year = withYear || d.getFullYear() !== new Date().getFullYear() ? ` ${d.getFullYear()},` : ''
  return `${d.getDate()}. ${d.getMonth() + 1}.${year} ${d.toTimeString().slice(0, 5)}`
}

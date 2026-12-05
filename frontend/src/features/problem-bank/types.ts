import type { FigureData } from '../../shared/figureLook'

/** A topic of the map and how many bank problems practise it: `count` ready ('ok'), `review` to check. */
export type Topic = { id: string; name: string; area: number; count: number; review: number }

export type Option = { text: string; why: string }

/** A problem of the bank with its solution. */
export type BankProblem = {
  id: string
  topic_id: string
  topics: string[]
  statement: string
  answer_type: 'number' | 'expression' | 'text' | 'choice'
  options: Option[] | null
  answer: string
  figure: FigureData | null
  /** What the figure check still found wrong after the AI's repair. */
  figure_issues: string[] | null
  /** What the generator's checks decided: 'review' still waits for the owner to look at it. */
  status: 'ok' | 'review'
  /** For a problem in review: what the checks still found wrong (after the rewrite, if there was one). */
  review_reasons: { check: string; code: string; message: string }[] | null
  /** Whether the problem is the AI's rewrite of a draft that failed a check. */
  rewritten: boolean
  model: string | null
  created_at: string
  hint: string | null
  short_explanation: string
  worked_solution: string
}

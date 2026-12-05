import type { FigureData } from '../../shared/figureLook'

/** A topic of the map; `bank` is how many problems of the problem bank practise it. */
export type Topic = { id: string; name: string; area: number; bank: number }

export type Option = { text: string; why: string }

export type Problem = {
  /** The problem's id in the database. */
  id: string
  statement: string
  answer_type: 'number' | 'expression' | 'text' | 'choice'
  options?: Option[]
  answer: string
  hint: string
  short_explanation: string
  worked_solution: string
  topics: string[]
  /** The problem's figure as data; the shared Figure component has it drawn for where it is shown. */
  figure?: FigureData | null
}

/** How a quiz was made: drawn from the problem bank, or written by the AI on the spot. */
export type QuizKind = 'bank' | 'generated'

export type SavedQuiz = { id: string; kind: QuizKind; topic_id: string; topic: string; created_at: string; count: number }

export type Quiz = { id: string; kind: QuizKind; topic_id: string; created_at: string; problems: Problem[] }

/** What the student did with one problem. */
export type Answered = { answer: string; correct: boolean; hintUsed: boolean }

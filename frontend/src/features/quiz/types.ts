import type { FigureData } from '../../shared/figureLook'

export type Topic = { id: string; name: string; area: number }

export type Option = { text: string; why: string }

export type Problem = {
  /** The problem's id in the database, when it is stored there. */
  id?: string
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

export type SavedQuiz = { id: string; topic_id: string; topic: string; created: string; count: number }

export type Quiz = { id: string; problems: Problem[] }

/** What the student did with one problem. */
export type Answered = { answer: string; correct: boolean; hintUsed: boolean }

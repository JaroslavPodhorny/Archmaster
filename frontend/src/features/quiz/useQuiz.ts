import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { createQuiz, fetchQuiz, fetchSaved, fetchStatus, fetchTopics } from './api'
import type { Answered, Quiz, SavedQuiz, Topic } from './types'

const NAME_KEY = 'archmaster.quiz.student'

function readName(): string {
  try {
    return localStorage.getItem(NAME_KEY) ?? ''
  } catch {
    return ''
  }
}

/** The quiz page's state. The open quiz and its problem number are in the address (?quiz=…&q=3);
 *  the answers given live only in this page. */
export function useQuiz() {
  const [params, setParams] = useSearchParams()
  const quizId = params.get('quiz')
  const position = Math.max(1, Number(params.get('q')) || 1)

  const [topics, setTopics] = useState<Topic[]>([])
  const [saved, setSaved] = useState<SavedQuiz[]>([])
  const [database, setDatabase] = useState(false)
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answers, setAnswers] = useState<Record<number, Answered>>({})
  const [error, setError] = useState<string | null>(null)
  const [generating, setGenerating] = useState(false)
  const [topic, setTopic] = useState('procenta')
  const [count, setCount] = useState(5)
  const [student, setStudentState] = useState(readName)

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([fetchTopics(controller.signal), fetchSaved(controller.signal), fetchStatus(controller.signal)])
      .then(([t, s, status]) => {
        setTopics(t)
        setSaved(s)
        setDatabase(status.database)
      })
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!quizId || quiz?.id === quizId) return
    const controller = new AbortController()
    fetchQuiz(quizId, controller.signal)
      .then((q) => {
        setQuiz(q)
        setAnswers({})
      })
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => controller.abort()
  }, [quizId, quiz?.id])

  const go = useCallback(
    (id: string | null, q = 1) => {
      const next = new URLSearchParams()
      if (id) next.set('quiz', id)
      if (id && q > 1) next.set('q', String(q))
      setParams(next)
    },
    [setParams],
  )

  async function generate() {
    setGenerating(true)
    setError(null)
    try {
      const q = await createQuiz(topic, count)
      setQuiz(q)
      setAnswers({})
      setSaved(await fetchSaved())
      go(q.id)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setGenerating(false)
    }
  }

  function setStudent(name: string) {
    setStudentState(name)
    try {
      localStorage.setItem(NAME_KEY, name)
    } catch {
      // Storage may be blocked; the name then lasts until reload.
    }
  }

  // The quiz loaded last stays in memory; it is shown only while the address names it.
  const shown = quizId && quiz?.id === quizId ? quiz : null
  const total = shown?.problems.length ?? 0
  // Past the last problem is the summary.
  const index = Math.min(position, total + 1) - 1

  return {
    quizIdInAddress: quizId,
    topics,
    saved,
    database,
    quiz: shown,
    answers,
    error,
    generating,
    topic,
    setTopic,
    count,
    setCount,
    student,
    setStudent,
    index,
    total,
    go,
    generate,
    record: (i: number, a: Answered) => setAnswers((prev) => ({ ...prev, [i]: a })),
    restart: () => {
      setAnswers({})
      if (quiz) go(quiz.id)
    },
  }
}

export type QuizState = ReturnType<typeof useQuiz>

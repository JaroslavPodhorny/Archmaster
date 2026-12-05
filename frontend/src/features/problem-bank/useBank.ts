import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { fetchProblems, fetchStatus, fetchTopics, generateProblems } from './api'
import type { BankProblem, Topic } from './types'

const DEFAULT_TOPIC = 'procenta'

/** The bank page's state. The topic and the open problem are in the address (?topic=…&problem=…).
 *  A generation runs on while the student looks around; its problems join the list when it ends. */
export function useBank() {
  const [params, setParams] = useSearchParams()
  const topic = params.get('topic') ?? DEFAULT_TOPIC
  const problemId = params.get('problem')

  const [topics, setTopics] = useState<Topic[]>([])
  const [database, setDatabase] = useState<boolean | null>(null)
  // The list of the topic it was loaded for, so a list of the previous topic is never shown.
  const [loaded, setLoaded] = useState<{ topic: string; problems: BankProblem[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [count, setCount] = useState(5)
  // The generation running now, if any.
  const [generating, setGenerating] = useState<{ topic: string; count: number } | null>(null)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([fetchTopics(controller.signal), fetchStatus(controller.signal)])
      .then(([t, status]) => {
        setTopics(t)
        setDatabase(status.database)
      })
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => controller.abort()
  }, [reload])

  useEffect(() => {
    if (!database) return
    const controller = new AbortController()
    fetchProblems(topic, controller.signal)
      .then((problems) => setLoaded({ topic, problems }))
      .catch((e: Error) => e.name !== 'AbortError' && setError(e.message))
    return () => controller.abort()
  }, [database, topic, reload])

  const show = useCallback(
    (next: { topic?: string; problem?: string | null }) => {
      const query = new URLSearchParams()
      query.set('topic', next.topic ?? topic)
      const problem = next.problem === undefined ? problemId : next.problem
      if (problem) query.set('problem', problem)
      setParams(query, { replace: true })
    },
    [setParams, topic, problemId],
  )

  async function generate() {
    const job = { topic, count }
    setGenerating(job)
    setError(null)
    try {
      const created = await generateProblems(job.topic, job.count)
      setReload((n) => n + 1)
      // Open the first new problem when the topic is still the one shown.
      if (created.length && new URLSearchParams(window.location.search).get('topic') === job.topic) {
        show({ topic: job.topic, problem: created[0].id })
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setGenerating(null)
    }
  }

  const problems = loaded?.topic === topic ? loaded.problems : null
  // The problem in the address, or the newest one.
  const index = problems ? Math.max(0, problems.findIndex((p) => p.id === problemId)) : 0

  return {
    topics,
    topic,
    database,
    problems,
    problem: problems?.[index] ?? null,
    index,
    error,
    count,
    setCount,
    generating,
    generate,
    setTopic: (id: string) => show({ topic: id, problem: null }),
    select: (id: string) => show({ problem: id }),
  }
}

export type BankState = ReturnType<typeof useBank>

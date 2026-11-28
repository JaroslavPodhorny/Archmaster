import { getJson, postJson } from '../../shared/http'
import type { Problem, Quiz, SavedQuiz, Topic } from './types'

export function fetchTopics(signal?: AbortSignal): Promise<Topic[]> {
  return getJson('/api/quiz/topics', signal)
}

export function fetchStatus(signal?: AbortSignal): Promise<{ database: boolean }> {
  return getJson('/api/quiz/status', signal)
}

export function fetchSaved(signal?: AbortSignal): Promise<SavedQuiz[]> {
  return getJson('/api/quiz/quizzes', signal)
}

export function fetchQuiz(id: string, signal?: AbortSignal): Promise<Quiz> {
  return getJson(`/api/quiz/quizzes/${encodeURIComponent(id)}`, signal)
}

/** Asks the AI for a new quiz; this takes a minute or two. */
export function createQuiz(topic: string, count: number): Promise<Quiz> {
  return postJson('/api/quiz/quizzes', { topic, count })
}

export function checkAnswer(
  problem: Problem,
  answer: string,
  extra: { student?: string; hintUsed: boolean; seconds: number },
): Promise<{ correct: boolean; recorded: boolean }> {
  return postJson('/api/quiz/answer', {
    answer,
    expected: problem.answer,
    answer_type: problem.answer_type,
    problem_id: problem.id ?? null,
    student: extra.student || null,
    solution_viewed: extra.hintUsed,
    seconds: extra.seconds,
  })
}

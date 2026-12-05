import { getJson, postJson } from '../../shared/http'
import type { BankProblem, Topic } from './types'

export function fetchTopics(signal?: AbortSignal): Promise<Topic[]> {
  return getJson('/api/bank/topics', signal)
}

export function fetchStatus(signal?: AbortSignal): Promise<{ database: boolean }> {
  return getJson('/api/bank/status', signal)
}

/** The bank's problems on a topic, newest first. */
export function fetchProblems(topic: string, signal?: AbortSignal): Promise<BankProblem[]> {
  return getJson(`/api/bank/problems?${new URLSearchParams({ topic })}`, signal)
}

/** Lets the AI write new problems into the bank; this takes a minute or two. Returns the new problems. */
export function generateProblems(topic: string, count: number): Promise<BankProblem[]> {
  return postJson('/api/bank/generate', { topic, count })
}

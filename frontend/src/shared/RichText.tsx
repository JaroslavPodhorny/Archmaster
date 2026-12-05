import { Fragment } from 'react'

const MARKUP = /\*\*(.+?)\*\*|\*(.+?)\*/g

/** Text in the light markup the problems and their figures share (backend/core/figures/text.py):
 *  *ABC* is a name (italic), **word** a word the student must not miss (semibold). Everything else is
 *  shown as written. */
export function RichText({ text }: { text: string }) {
  const parts: React.ReactNode[] = []
  let at = 0
  for (const m of text.matchAll(MARKUP)) {
    if (m.index > at) parts.push(text.slice(at, m.index))
    parts.push(
      m[1] !== undefined ? (
        <strong key={m.index} className="font-semibold">{m[1]}</strong>
      ) : (
        <em key={m.index}>{m[2]}</em>
      ),
    )
    at = m.index + m[0].length
  }
  if (at < text.length) parts.push(text.slice(at))
  return <Fragment>{parts}</Fragment>
}

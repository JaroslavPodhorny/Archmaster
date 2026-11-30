import { useEffect, useRef, useState } from 'react'
import { APP_FIGURE_LOOK, type FigureData, type FigureLook } from './figureLook'
import { postJson } from './http'

type Props = {
  figure: FigureData
  look?: FigureLook
  /** Label size relative to the text around the figure (1 = the same). */
  textScale?: number
  /** Parts to emphasise, for explanations: 'AB', 'ABC', '∠B'. */
  emphasis?: string[]
  className?: string
}

const STEP = 20 // px: the room is measured in steps, so resizing does not redraw on every pixel

/** A figure drawn for the place it is in: it measures the font size around it and the room it has, and
 *  has the backend draw the figure's data with those and the given look, so nothing is scaled. It is
 *  drawn again when the room changes. Knows nothing about the page it is on. */
export function Figure({ figure, look, textScale = 1, emphasis, className }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [place, setPlace] = useState<{ text: number; width: number } | null>(null)
  const [svg, setSvg] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)
  const lookKey = JSON.stringify({ ...APP_FIGURE_LOOK, ...look, palette: { ...APP_FIGURE_LOOK.palette, ...look?.palette } })
  const emphasisKey = (emphasis ?? []).join('|')

  useEffect(() => {
    const el = ref.current
    if (!el) return
    // The observer reports the size once on start and again on every change. Small changes are ignored
    // (a scroll bar coming and going must not make the figure flip between two sizes), and a resize is
    // waited out before the figure is drawn again.
    let timer = 0
    const observer = new ResizeObserver(() => {
      window.clearTimeout(timer)
      timer = window.setTimeout(() => {
        const text = parseFloat(getComputedStyle(el).fontSize) || 15
        const width = Math.floor(el.clientWidth / STEP) * STEP
        setPlace((prev) =>
          prev && prev.text === text && Math.abs(prev.width - width) < 2 * STEP ? prev : { text, width },
        )
      }, 120)
    })
    observer.observe(el)
    return () => {
      window.clearTimeout(timer)
      observer.disconnect()
    }
  }, [])

  useEffect(() => {
    if (!place || place.width < 120) return
    const merged = JSON.parse(lookKey) as FigureLook
    const params = {
      text: Math.round(place.text * textScale * 4) / 4,
      width: place.width,
      weight: merged.weight,
      font: merged.font,
      name_font: merged.nameFont,
      marks: merged.marks,
      palette: merged.palette,
    }
    const controller = new AbortController()
    postJson<{ svg: string }>(
      '/api/figures/render',
      { figure, params, emphasis: emphasisKey ? emphasisKey.split('|') : [] },
      controller.signal,
    )
      .then((r) => {
        setSvg(r.svg)
        setFailed(false)
      })
      .catch((e: Error) => e.name !== 'AbortError' && setFailed(true))
    return () => controller.abort()
  }, [figure, lookKey, textScale, emphasisKey, place])

  return (
    <div ref={ref} className={className}>
      {svg ? (
        // The backend's own SVG: every text in it is escaped.
        <div className="[&_svg]:mx-auto [&_svg]:block [&_svg]:h-auto [&_svg]:max-w-full" dangerouslySetInnerHTML={{ __html: svg }} />
      ) : (
        <div className="grid min-h-40 place-items-center text-small text-faint">
          {failed ? 'Obrázek se nepodařilo nakreslit.' : ''}
        </div>
      )}
    </div>
  )
}

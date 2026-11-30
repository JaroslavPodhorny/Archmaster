// The data a figure is and the look it is drawn in; the Figure component draws it.

/** A figure as data (backend/core/figures/spec.py): what is in it, not how it looks. */
export type FigureData = { panels: unknown[]; illustrative?: boolean }

/** How a figure is drawn (backend/core/figures/design.py, Params), apart from its label size and room,
 *  which the component measures. Every size follows from these by the backend's design rules. */
export type FigureLook = {
  /** 0 light ... 1 heavy */
  weight?: number
  font?: string
  /** points and variables; the label font when left out */
  nameFont?: string
  /** 'modern' or 'exam' (the conventions of the printed tests) */
  marks?: 'modern' | 'exam'
  palette?: Partial<Record<'ink' | 'muted' | 'faint' | 'grid' | 'page' | 'light' | 'mid' | 'dark', string>>
}

/** The app's own look: its font and its theme tokens, so a figure follows light and dark mode. A feature
 *  passes only what it wants different. */
export const APP_FIGURE_LOOK: FigureLook = {
  weight: 0.15,
  font: "ui-sans-serif, -apple-system, system-ui, 'Segoe UI', sans-serif",
  marks: 'modern',
  palette: {
    ink: 'var(--color-ink)',
    muted: 'var(--color-muted)',
    faint: 'var(--color-faint)',
    grid: 'var(--color-line)',
    page: 'var(--color-page)',
    light: 'var(--color-tint)',
    mid: 'var(--color-edge)',
    dark: 'var(--color-faint)',
  },
}

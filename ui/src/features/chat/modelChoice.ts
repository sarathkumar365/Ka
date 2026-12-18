import type { ModelInfo, ModelList } from '../../lib/api'

/** A chat's model and thinking level; null is the default (server `effective_choice`). */
export type Choice = { model: string | null; effort: string | null }
export const NO_CHOICE: Choice = { model: null, effort: null }

/** The effort word as the person sees it: `none` is Off. */
export const effortLabel = (e: string) => (e === 'none' ? 'Off' : e)

/** The chip is short: OpenRouter's `Vendor: Name` loses the vendor (the sheet keeps it). */
export function chipLabel(m: ModelInfo | undefined, effort: string | null): string {
  if (!m) return ''
  const name = m.name.replace(/^[^:]*:\s*/, '')
  if (!m.efforts.length || effort === null) return name
  return `${name} · Thinking: ${effort === 'none' ? 'off' : effort}`
}

/** A model switch drops the old level: the new model starts at its own default. */
export function pickModel(models: ModelInfo[], id: string): Choice {
  return { model: id, effort: models.find((m) => m.id === id)?.default_effort ?? null }
}

/** What a choice means on the server (`routing._chosen`): no model is the configured one; no
 *  effort is the configured level on the configured model, else the model's own default. */
export function shown(list: ModelList, c: Choice): { model: ModelInfo | undefined; effort: string | null } {
  const id = c.model ?? list.default.model
  const model = list.models.find((m) => m.id === id) ?? list.models[0]
  const configured = model?.id === list.default.model ? list.default.effort : null
  return { model, effort: c.effort ?? configured ?? model?.default_effort ?? null }
}

/** The fields a send adds: only what would answer differently from the chat as stored. */
export function changes(list: ModelList, stored: Choice, choice: Choice): { model?: string; effort?: string } {
  if (!list.enabled) return {}
  const was = shown(list, stored)
  const now = shown(list, choice)
  return {
    ...(now.model && now.model.id !== was.model?.id ? { model: now.model.id } : {}),
    ...(now.effort !== null && now.effort !== was.effort ? { effort: now.effort } : {}),
  }
}

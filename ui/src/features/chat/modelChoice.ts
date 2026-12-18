import type { ModelInfo, ModelList } from '../../lib/api'

/** A chat's model and thinking level; null is the default (server `effective_choice`). */
export type Choice = { model: string | null; effort: string | null }
export const NO_CHOICE: Choice = { model: null, effort: null }

/** The effort word as the person sees it: `none` is Off. */
export const effortLabel = (e: string) => (e === 'none' ? 'Off' : e)

/** The chip is short: OpenRouter's `Vendor: Name` loses the vendor (the sheet keeps it). */
export function chipLabel(m: ModelInfo | undefined, effort: string | null): string {
  if (!m) return ''
  const name = m.name.replace(/^[^:/]+:\s+(?=\S)/, '')
  if (!m.efforts.length || effort === null) return name
  return `${name} · Thinking: ${effort === 'none' ? 'off' : effort}`
}

/** A model switch drops the old level: the new model starts where a fresh chat would, at the
 *  configured level for the configured model, else at the model's own default. */
export function pickModel(list: ModelList, id: string): Choice {
  return { model: id, effort: shown(list, { model: id, effort: null }).effort }
}

/** What a choice means on the server (`routing._chosen`): no model is the configured one; no
 *  effort is the configured level on the configured model, else the model's own default. */
export function shown(list: ModelList, c: Choice): { model: ModelInfo | undefined; effort: string | null } {
  const id = c.model ?? list.default.model
  const model = list.models.find((m) => m.id === id) ?? list.models[0]
  const configured = model?.id === list.default.model ? list.default.effort : null
  return { model, effort: c.effort ?? configured ?? model?.default_effort ?? null }
}

type Sent = { model?: string; effort?: string }

/** The fields a send adds: only what would answer differently from the chat as stored. A switch
 *  to another model stores no level (server `requested_choice`), so the level goes with it
 *  whenever that reset would answer differently. */
export function changes(list: ModelList, stored: Choice, choice: Choice): Sent {
  if (!list.enabled) return {}
  const now = shown(list, choice)
  const switched = now.model !== undefined && now.model.id !== shown(list, stored).model?.id
  const base = switched ? { model: now.model!.id, effort: null } : stored
  return {
    ...(switched ? { model: now.model!.id } : {}),
    ...(now.effort !== null && now.effort !== shown(list, base).effort ? { effort: now.effort } : {}),
  }
}

/** What the server stores for a send, so the page compares the next one against the truth. */
export function afterSend(stored: Choice, sent: Sent): Choice {
  if (sent.model !== undefined) return { model: sent.model, effort: sent.effort ?? null }
  if (sent.effort !== undefined) return { ...stored, effort: sent.effort }
  return stored
}

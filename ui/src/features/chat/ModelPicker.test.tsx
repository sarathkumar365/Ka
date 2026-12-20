import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import type { ModelInfo, ModelList } from '../../lib/api'
import { afterSend, changes, chipLabel, NO_CHOICE, pickModel } from './modelChoice'
import { ModelPicker } from './ModelPicker'

const terra: ModelInfo = {
  id: 'openai/gpt-6.1-terra', name: 'OpenAI: GPT-6.1 Terra', vision: true,
  efforts: ['none', 'low', 'medium', 'high'], default_effort: 'medium', can_turn_off: true,
}
const opus: ModelInfo = {
  id: 'anthropic/claude-opus-5', name: 'Anthropic: Claude Opus 5', vision: true,
  efforts: ['low', 'medium', 'high'], default_effort: 'high', can_turn_off: false,
}
const plain: ModelInfo = {
  id: 'example/plain', name: 'Plain', vision: false, efforts: [], default_effort: null, can_turn_off: false,
}
const list: ModelList = {
  default: { model: terra.id, effort: 'medium' },
  models: [terra, opus, plain],
  enabled: true,
}

test('chip label: name without the vendor, thinking word, off for none, name only without efforts', () => {
  expect(chipLabel(terra, 'medium')).toBe('GPT-6.1 Terra · Thinking: medium')
  expect(chipLabel(terra, 'none')).toBe('GPT-6.1 Terra · Thinking: off')
  expect(chipLabel(plain, null)).toBe('Plain')
  expect(chipLabel({ ...plain, name: 'vendor/model:free' }, null)).toBe('vendor/model:free')
  expect(chipLabel({ ...plain, name: 'Odd name:' }, null)).toBe('Odd name:')
  expect(chipLabel({ ...opus, name: 'Anthropic: Claude Opus 5.5' }, 'low')).toBe('Claude Opus 5.5 · Thinking: low')
})

test("switching model resets the thinking level to that model's default", () => {
  expect(pickModel(list, opus.id)).toEqual({ model: opus.id, effort: 'high' })
  expect(pickModel(list, plain.id)).toEqual({ model: plain.id, effort: null })
})

test('picking the configured model again restores the configured level, as a fresh chat shows', () => {
  const configured = { ...list, default: { model: terra.id, effort: 'low' } }
  expect(pickModel(configured, terra.id)).toEqual({ model: terra.id, effort: 'low' })
  // back from opus: the server's null on a switch is the configured level, so no effort is sent
  const sent = changes(configured, { model: opus.id, effort: 'high' }, pickModel(configured, terra.id))
  expect(sent).toEqual({ model: terra.id })
  expect(afterSend({ model: opus.id, effort: 'high' }, sent)).toEqual({ model: terra.id, effort: null })
})

test('a model switch sends the level whenever it differs from the reset the server stores', () => {
  // opus at its default: the switch alone stores null, which is opus's default
  expect(changes(list, NO_CHOICE, pickModel(list, opus.id))).toEqual({ model: opus.id })
  // a level other than the new model's default travels with the switch
  const sent = changes(list, { model: terra.id, effort: 'high' }, { model: opus.id, effort: 'low' })
  expect(sent).toEqual({ model: opus.id, effort: 'low' })
  expect(afterSend({ model: terra.id, effort: 'high' }, sent)).toEqual({ model: opus.id, effort: 'low' })
  expect(afterSend({ model: opus.id, effort: 'high' }, { effort: 'low' })).toEqual({ model: opus.id, effort: 'low' })
})

test('a send carries only what differs from the chat as stored', () => {
  expect(changes(list, NO_CHOICE, NO_CHOICE)).toEqual({})
  // the default model picked again at the configured level changes nothing
  expect(changes(list, NO_CHOICE, pickModel(list, terra.id))).toEqual({})
  expect(changes(list, NO_CHOICE, { model: opus.id, effort: 'low' })).toEqual({ model: opus.id, effort: 'low' })
  expect(changes(list, { model: opus.id, effort: 'low' }, { model: opus.id, effort: 'low' })).toEqual({})
  expect(changes({ ...list, enabled: false }, NO_CHOICE, { model: opus.id, effort: 'low' })).toEqual({})
})

const picker = (over: Partial<Parameters<typeof ModelPicker>[0]> = {}) => {
  const onChange = vi.fn()
  render(<ModelPicker list={list} choice={NO_CHOICE} onChange={onChange} disabled={false} {...over} />)
  return onChange
}

test('the sheet offers Off only for a model that can turn thinking off', () => {
  const onChange = picker()
  fireEvent.click(screen.getByRole('button', { name: 'GPT-6.1 Terra · Thinking: medium' }))
  expect(screen.getByRole('menuitemradio', { name: 'Off' })).toBeTruthy()
  fireEvent.click(screen.getByRole('menuitemradio', { name: 'Off' }))
  expect(onChange).toHaveBeenLastCalledWith({ model: terra.id, effort: 'none' })
  fireEvent.click(screen.getByRole('menuitemradio', { name: /Claude Opus 5/ }))
  expect(onChange).toHaveBeenLastCalledWith({ model: opus.id, effort: 'high' })
})

test('the sheet shows no Off for a model that cannot turn thinking off', () => {
  picker({ choice: { model: opus.id, effort: 'low' } })
  fireEvent.click(screen.getByRole('button', { name: 'Claude Opus 5 · Thinking: low' }))
  expect(screen.getByRole('menuitemradio', { name: 'low' })).toBeTruthy()
  expect(screen.queryByRole('menuitemradio', { name: 'Off' })).toBeNull()
})

test('a turn starting closes the sheet; it stays closed after the turn', () => {
  const props = { list, choice: NO_CHOICE, onChange: () => {} }
  const { rerender } = render(<ModelPicker {...props} disabled={false} />)
  fireEvent.click(screen.getByRole('button', { name: /GPT-6.1 Terra/ }))
  expect(screen.queryByRole('menu')).not.toBeNull()
  rerender(<ModelPicker {...props} disabled={true} />)
  rerender(<ModelPicker {...props} disabled={false} />)
  expect(screen.queryByRole('menu')).toBeNull()
})

test('hidden when the picker is off; the chip is disabled while a turn runs', () => {
  const { container } = render(
    <ModelPicker list={{ ...list, enabled: false }} choice={NO_CHOICE} onChange={() => {}} disabled={false} />,
  )
  expect(container.innerHTML).toBe('')
  picker({ disabled: true })
  expect((screen.getByRole('button', { name: /GPT-6.1 Terra/ }) as HTMLButtonElement).disabled).toBe(true)
})

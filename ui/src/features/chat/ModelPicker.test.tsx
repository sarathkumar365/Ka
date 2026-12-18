import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import type { ModelInfo, ModelList } from '../../lib/api'
import { changes, chipLabel, NO_CHOICE, pickModel } from './modelChoice'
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
})

test("switching model resets the thinking level to that model's default", () => {
  expect(pickModel(list.models, opus.id)).toEqual({ model: opus.id, effort: 'high' })
  expect(pickModel(list.models, plain.id)).toEqual({ model: plain.id, effort: null })
})

test('a send carries only what differs from the chat as stored', () => {
  expect(changes(list, NO_CHOICE, NO_CHOICE)).toEqual({})
  // the default model picked again at the configured level changes nothing
  expect(changes(list, NO_CHOICE, pickModel(list.models, terra.id))).toEqual({})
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
  expect(screen.getByRole('button', { name: 'Off' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Off' }))
  expect(onChange).toHaveBeenLastCalledWith({ model: terra.id, effort: 'none' })
  fireEvent.click(screen.getByRole('button', { name: /Claude Opus 5/ }))
  expect(onChange).toHaveBeenLastCalledWith({ model: opus.id, effort: 'high' })
})

test('the sheet shows no Off for a model that cannot turn thinking off', () => {
  picker({ choice: { model: opus.id, effort: 'low' } })
  fireEvent.click(screen.getByRole('button', { name: 'Claude Opus 5 · Thinking: low' }))
  expect(screen.getByRole('button', { name: 'low' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Off' })).toBeNull()
})

test('hidden when the picker is off; the chip is disabled while a turn runs', () => {
  const { container } = render(
    <ModelPicker list={{ ...list, enabled: false }} choice={NO_CHOICE} onChange={() => {}} disabled={false} />,
  )
  expect(container.innerHTML).toBe('')
  picker({ disabled: true })
  expect((screen.getByRole('button', { name: /GPT-6.1 Terra/ }) as HTMLButtonElement).disabled).toBe(true)
})

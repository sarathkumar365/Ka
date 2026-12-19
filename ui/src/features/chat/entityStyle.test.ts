import { expect, test } from 'vitest'
import { entityMode, entityStyle } from './entityStyle'

test('typing only applies on the empty home', () => {
  expect(entityMode('idle', false, true)).toBe('typing')
  expect(entityMode('idle', true, true)).toBe('docked')
})

test('entity tops are plain percentages, so a keyboard opening never starts a transition', () => {
  // the bottom inset (home bar or keyboard) lives on .entity-stage; a var() here would change the
  // computed top whenever --kb changes and the entity would glide behind the composer
  for (const mode of ['typing', 'waiting', 'docked'] as const)
    expect(entityStyle(mode, 0).t).not.toContain('var(')
  expect(entityStyle('typing', 0).t).toBe('calc(100% - 80px)')
})

test('listening docks the entity as the bright waiting ring', () => {
  expect(entityMode('idle', false, false, true)).toBe('listening')
  expect(entityMode('idle', true, true, true)).toBe('listening')
  const { tr: _a, tr2: _b, ...listen } = entityStyle('listening', 0)
  const { tr: _c, tr2: _d, ...wait } = entityStyle('waiting', 0)
  expect(listen).toEqual(wait)
})

test('while Ka works the composer shows no ring of its own', () => {
  expect(entityMode('thinking', true, false, false)).toBe('docked')
})

test('the entity stays docked and still while Ka works, searching too', () => {
  expect(entityMode('searching', true, false)).toBe('docked')
  expect(entityMode('thinking', true, false)).toBe('docked')
})

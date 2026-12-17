import { expect, test } from 'vitest'
import { barHeight, rms } from './wave'

test('speech rises, pauses are flat', () => {
  expect(barHeight(0)).toBe(0)
  expect(barHeight(0.019)).toBe(0)
  expect(barHeight(0.5)).toBe(1)
  const mid = barHeight(0.07)
  expect(mid).toBeGreaterThan(0.3)
  expect(mid).toBeLessThan(1)
  expect(rms(new Float32Array([0.5, -0.5, 0.5, -0.5]))).toBeCloseTo(0.5)
})

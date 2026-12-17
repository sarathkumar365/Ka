/** Loudness of one analyser frame: root mean square of the samples (-1 to 1). */
export function rms(samples: Float32Array): number {
  if (!samples.length) return 0
  let sum = 0
  for (const v of samples) sum += v * v
  return Math.sqrt(sum / samples.length)
}

/** One bar of the dictation wave, 0 to 1. Under the floor (room hum, a pause) it is 0, drawn as
 *  a dot; the square root lifts quiet speech so normal talking fills most of the height. */
export function barHeight(level: number, floor = 0.02): number {
  if (level < floor) return 0
  return Math.min(1, Math.sqrt((level - floor) / 0.2))
}

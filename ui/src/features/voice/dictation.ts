/** One spoken message: record, upload, done. Pure, so the flow is testable without a microphone. */
export type Dictation =
  | { s: 'idle' }
  | { s: 'starting' }
  | { s: 'recording'; since: number }
  | { s: 'sending'; blob: Blob }
  | { s: 'failed'; blob: Blob; message: string }

export type DictationAction =
  | { t: 'start' }
  | { t: 'started'; at: number }
  | { t: 'stopped'; blob: Blob; ms: number }
  | { t: 'sent' }
  | { t: 'failed'; message: string }
  | { t: 'retry' }
  | { t: 'interrupted' }
  | { t: 'reset' }

export const MIN_MS = 1000 // shorter is a stray tap; speech models invent text for it
export const MAX_MS = 120_000

const idle: Dictation = { s: 'idle' }

export function dictate(d: Dictation, a: DictationAction): Dictation {
  switch (a.t) {
    case 'reset':
      return idle
    case 'start':
      return d.s === 'idle' ? { s: 'starting' } : d
    case 'started':
      return d.s === 'starting' ? { s: 'recording', since: a.at } : d
    case 'stopped':
      if (d.s !== 'recording') return d
      return a.ms < MIN_MS ? idle : { s: 'sending', blob: a.blob }
    case 'interrupted':
      return d.s === 'starting' || d.s === 'recording' ? idle : d
    case 'sent':
      return d.s === 'sending' ? idle : d
    case 'failed':
      return d.s === 'sending' ? { s: 'failed', blob: d.blob, message: a.message } : d
    case 'retry':
      return d.s === 'failed' ? { s: 'sending', blob: d.blob } : d
  }
}

/** One recording per tap. The mic and the wake lock are released as soon as it ends, so the iOS
 * mic indicator goes off and a car's Bluetooth leaves call mode. */
const TYPES = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm'] // iOS records mp4 only

export function pickMime(isSupported: (t: string) => boolean): string | undefined {
  return TYPES.find((t) => isSupported(t))
}

const STOP_MS = 3000

export type Recording = { stop(): Promise<Blob>; cancel(): void }

export function micError(e: unknown): string {
  const name = (e as { name?: string } | null)?.name
  if (name === 'NotAllowedError') return "Ka can't use the microphone. Allow it for this site in your browser settings."
  if (name === 'NotFoundError') return 'No microphone found.'
  if (name === 'InsecureContext') return 'Voice needs the secure (https) address.'
  return "The microphone didn't start."
}

export async function startRecording(): Promise<Recording> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    throw Object.assign(new Error('insecure'), { name: 'InsecureContext' })
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
  const mime = pickMime((t) => MediaRecorder.isTypeSupported(t))
  let recorder: MediaRecorder
  try {
    recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
  } catch (e) {
    stream.getTracks().forEach((t) => t.stop())
    throw e
  }
  // iOS locks the screen after 30 s by default, which ends the recording.
  let lock: WakeLockSentinel | null = null
  navigator.wakeLock?.request('screen').then((l) => (lock = l), () => {})
  const chunks: Blob[] = []
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data)
  const release = () => {
    stream.getTracks().forEach((t) => t.stop())
    lock?.release().catch(() => {})
    lock = null
  }
  recorder.start(1000) // a timeslice: without one some iOS versions hand back an empty blob
  return {
    stop: () =>
      new Promise<Blob>((resolve) => {
        let settled = false
        const finish = () => {
          if (settled) return
          settled = true
          clearTimeout(guard)
          recorder.onstop = null
          release()
          resolve(new Blob(chunks, { type: recorder.mimeType || mime || 'audio/mp4' }))
        }
        // after an audio interruption iOS may never fire onstop: send what was collected
        const guard = setTimeout(finish, STOP_MS)
        recorder.onstop = finish
        if (recorder.state === 'inactive') finish()
        else recorder.stop()
      }),
    cancel: () => {
      recorder.onstop = null
      if (recorder.state !== 'inactive') recorder.stop()
      release()
    },
  }
}

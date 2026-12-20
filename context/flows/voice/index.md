# Flow: voice

**Summary.** Voice is Ka's family of spoken input. Today it is dictation: tap the mic, speak, tap again, and the phone uploads the clip to `POST /api/voice/transcribe`, which returns the text, and the chat sends that text exactly as if it were typed. A later live mode (streaming words, Ka speaking back) joins this folder and `server/voice/`, `ui/src/features/voice/` without changing dictation.

```mermaid
sequenceDiagram
    participant P as Phone (useDictation)
    participant V as server/api/voice.py
    participant T as server/voice/transcribe.py
    participant O as OpenAI transcription
    participant C as POST /api/chat
    P->>P: MediaRecorder, one clip (max 2 min)
    P->>V: multipart audio
    V->>T: transcribe(bytes, mime)
    T->>O: voice.mp4, no prompt
    O-->>T: text
    V-->>P: {"text"} after clean_transcript
    P->>C: send(text), the usual chat stream
```

## Worked example

In the car the owner taps the mic. `useDictation.toggle` calls `startRecording` (`recorder.ts`): `getUserMedia` opens the mic, `pickMime` chooses `audio/mp4` (the only type iOS records), `MediaRecorder.start(1000)` collects a chunk every second (without a timeslice some iOS versions return an empty blob), and a screen wake lock stops iOS locking the screen after 30 s, which would end the recording. The placeholder goes blank (owner, 19 Dec: the wave drew over `Listening 0:07`); the hidden status line still says `Listening 0:07` to screen readers, and the entity docks as the bright ring. A live wave runs in the box (`Wave.tsx`): every 50 ms the loudness of the recorded stream (`AnalyserNode` on the same `MediaStream`, so no second mic prompt and nothing sent changes; `rms`) becomes one bar (`barHeight`: 0 under 0.02, then a square-root rise), newest on the right, so speech shows tall bars and a pause a row of dots. It is drawn on a canvas in `requestAnimationFrame`, not through React renders. The `AudioContext` is made inside the tap (`useDictation.toggle`) because iOS keeps one made after an await silent; the recording closes it on release. While the clip uploads the bars freeze. A second tap stops it; the mic tracks and the wake lock are released at once, so the mic indicator goes off and the car's Bluetooth leaves call mode. A clip under 1 s is dropped without uploading.

`api.transcribe` posts the blob. The route counts the call against a 30 per 10 minutes limit per account, checks the type with `file_name_for` (OpenAI reads the format from the file name, so `audio/mp4` must arrive as `voice.mp4`), refuses bodies under 1 KB or over 10 MB (an oversize body gets 413 in `app.py` before it is spooled), then runs `OpenAITranscriber.transcribe` in a worker thread. The model is `voice.model` in `config.yaml` (`gpt-4o-mini-transcribe` by default). `clean_transcript` drops empty text and the phrases speech models invent over silence ("Thank you for watching."). The text comes back, `ChatPage` passes it to `send`, and it appears as the owner's bubble before Ka thinks. With files picked, the text waits while any still upload (`dictationAction`), then sends with them; if one failed, the words go into the box with "A file didn't upload. Your words are in the box.", so neither the file nor the words are lost (KA-052). The waiting words belong to their chat (`useHeldDictation`): switching chats drops them, a second clip joins them, and a typed send takes them along instead of sending them again afterwards.

## Why this way

- **Batch, not browser speech recognition.** The browser's own recognizer is unreliable in the iPhone home-screen app, stops after short pauses and punctuates poorly. Live streaming would show words sooner but loses them when the mobile signal drops; a recorded clip survives and can be retried.
- **No review step.** The owner wants hands-free: the transcript is sent as is. The bubble shows what Ka heard, and writes still need the Yes tap.
- **Chat flow untouched.** Transcription is its own call, so the chat's 409/429 rules, the private marker and approvals apply to spoken messages unchanged.
- **No prompt.** A transcription prompt helps spell names, but on short or quiet clips the model returns the prompt itself as the transcript: a spoken "hi" came back as the hint sentence and went to Ka. So no prompt is sent. The audio goes to OpenAI, in finance chats too (owner's call). `voice.base_url` can later point at a local OpenAI-compatible Whisper server.
- **Nothing kept.** The clip lives only for the request (Starlette spools a clip over 1 MB, about a minute, to an unnamed temp file deleted when the request ends); logs carry size, type and seconds, never text.

## Failure cases

| Case | Result |
|---|---|
| `OPENAI_API_KEY` not set and no `voice.base_url` | no mic (`voice_ready` false in `/api/settings`); the route answers 503 if called. A local server at `base_url` needs no key. |
| Any other failed call (login, settings, pending, loops, intake) | `errorText`: the server's text for a 4xx, "Connection lost." for a dropped connection, otherwise "Something went wrong. Try again."; a browser error (`DOMException`) is never shown, only `micError`'s copy |
| Mic permission denied | notice "Ka can't use the microphone. Allow it for this site in your browser settings." |
| Plain http address | notice "Voice needs the secure (https) address." |
| Ka leaves the screen mid-recording | recording dropped, notice "Recording stopped when Ka left the screen." |
| Clip under 1 s | nothing sent |
| Silence or noise only | 422, notice "Didn't catch that." |
| Unsupported type, under 1 KB | 400, clip dropped |
| Over 10 MB | 413 "The recording is too long." |
| 31st clip in 10 minutes | 429 "Too many voice messages. Wait a few minutes." |
| `OPENAI_API_KEY` missing ("Voice isn't set up on this server."), or OpenAI out of credits | 503 with that reason shown; clip dropped, since a retry cannot help |
| Upload lost, no answer within 90 s, or provider error (502) | clip kept; placeholder "Couldn't send the recording. Tap the mic to try again."; typing instead drops it |
| Chat switched while transcribing | upload aborted, nothing sent |
| Tap while the mic is still opening | cancels; a late mic is released |
| Recorder never reports stopping (iOS after an audio interruption) | after 3 s the collected audio is sent |

## Not verified here

Run on the iPhone home-screen app: first tap asks for the mic; whether the prompt repeats per launch or per tap (if per tap, keep one stream open per screen visit, a `recorder.ts` change); a 60 s message with the phone untouched still arrives (wake lock); music over car Bluetooth resumes after sending. The desktop end-to-end check was not run either (see the plan's Task 4).

Source: `server/voice/*`, `server/api/voice.py`, `server/api/app.py`, `server/config.py`, `ui/src/features/voice/*`, `ui/src/features/chat/{Composer,ChatPage}.tsx, ui/src/features/chat/entityStyle.ts`

Interview questions: [voice.interview.md](../interview/voice.interview.md)

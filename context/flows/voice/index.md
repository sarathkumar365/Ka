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

## Details

- [Worked example](worked-example.md): one dictated message traced from the tap to the sent text, with file and function names.
- [Failure cases](failures.md): what the person sees when the key, the microphone, the network or the transcriber fails.

## Why this way

- **Batch, not browser speech recognition.** The browser's own recognizer is unreliable in the iPhone home-screen app, stops after short pauses and punctuates poorly. Live streaming would show words sooner but loses them when the mobile signal drops; a recorded clip survives and can be retried.
- **No review step.** The owner wants hands-free: the transcript is sent as is. The bubble shows what Ka heard, and writes still need the Yes tap.
- **Chat flow untouched.** Transcription is its own call, so the chat's 409/429 rules, the private marker and approvals apply to spoken messages unchanged.
- **No prompt.** A transcription prompt helps spell names, but on short or quiet clips the model returns the prompt itself as the transcript: a spoken "hi" came back as the hint sentence and went to Ka. So no prompt is sent. The audio goes to OpenAI, in finance chats too (owner's call). `voice.base_url` can later point at a local OpenAI-compatible Whisper server.
- **Nothing kept.** The clip lives only for the request (Starlette spools a clip over 1 MB, about a minute, to an unnamed temp file deleted when the request ends); logs carry size, type and seconds, never text.


## Not verified here

Run on the iPhone home-screen app: first tap asks for the mic; whether the prompt repeats per launch or per tap (if per tap, keep one stream open per screen visit, a `recorder.ts` change); a 60 s message with the phone untouched still arrives (wake lock); music over car Bluetooth resumes after sending. The desktop end-to-end check was not run either (see the plan's Task 4).

Source: `server/voice/*`, `server/api/voice.py`, `server/api/app.py`, `server/config.py`, `ui/src/features/voice/*`, `ui/src/features/chat/{Composer,ChatPage}.tsx, ui/src/features/chat/entityStyle.ts`

Interview questions: [voice.interview.md](../interview/voice.interview.md)

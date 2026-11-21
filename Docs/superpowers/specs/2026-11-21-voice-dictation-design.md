# Voice dictation design (2026-11-21)

## Intent

The owner wants to talk to Ka hands-free on the phone, mainly in the car. Input only: speak, and the words go to Ka as the message. Ka does not speak back. This replaces the v1 idea of the browser's own speech-to-text (decisions.md, "Voice") because that path is unreliable in the iPhone home-screen app, weak on punctuation and long speech, and stops after short pauses.

## Goals

- One tap starts recording, one tap stops it, and the transcript is sent to Ka as the user message with no review step.
- Good accuracy and punctuation on the phone, including the home-screen app over Tailscale.
- Holds up on a weak mobile signal: the audio is recorded on the phone and uploaded once.
- Code lives in its own `voice` area so a later live mode (realtime streaming, Ka speaking back) joins the same family without touching dictation.

## Non-goals

- Live words while speaking, Ka speaking answers, a wake word, background listening, voice approvals.
- Local Whisper now. The config allows an OpenAI-compatible `base_url`, so a local server can be added later without code change.

## Anti-goals

- A misheard or invented message is sent without the owner being able to see it. The transcript always shows as the user's bubble, and writes still need the Yes tap.
- Silence or road noise sends "Thank you for watching." to Ka.
- Audio or transcripts kept on disk or written to logs or traces.

## Constraints

- Feature flag `voice`, default off (AGENTS.md).
- The chat flow (`POST /api/chat`) does not change. The UI calls `POST /api/voice/transcribe`, then sends the returned text through the existing chat stream, so the 409 and 429 rules still apply.
- HTTPS or localhost is required for the microphone. Tailscale serve gives HTTPS.
- OpenAI's transcription endpoint takes up to 25 MB in mp3, mp4, mpeg, mpga, m4a, wav or webm, and reads the format from the file name.

## Approaches

| | Browser speech recognition | Record, then transcribe on the server (batch) | Record and stream live |
|---|---|---|---|
| Accuracy and punctuation | Weak | Strong | Strong, slightly lower |
| iPhone home-screen app | Unsure | Works (MediaRecorder since iOS 14.3) | Works |
| Weak signal | n/a | Survives: upload after recording, retry kept audio | Drops lose words |
| Cost | Free | About $0.003 a minute | About the same |
| Work | Small | Medium | About twice batch |

Picked: batch, with no review step (owner's call). Live streaming waits for the later live mode.

## Decided with the owner

- Mic button in the composer, shown while the box is empty and the flag is on. Tap to start, tap to stop and send. Auto-stop and send at 2 minutes.
- Status in the composer placeholder: "Listening 0:12", then "Transcribing", then the usual "Thinking".
- Transcript appears as the user's message bubble.
- Clips under 1 second are dropped. Known silence phrases are dropped. An empty transcript sends nothing.
- Failure keeps the audio on the phone; the mic retries it.
- Works in every chat, finance ones included. Audio goes to OpenAI (`gpt-4o-mini-transcribe`, set in `config.yaml`). The server keeps nothing.

## Builder's calls (marked as such in the plan)

- The transcription hint is a fixed sentence naming Ka. Account and merchant names are not sent, because they are finance data that the private routing keeps off cloud models; this narrows what was discussed.
- The screen is kept awake while recording (Wake Lock), because iOS locks after 30 seconds by default and a locked screen ends the recording.
- The microphone is opened per recording and released at once, so the iOS mic indicator turns off and a car's Bluetooth leaves call mode.
- If Ka leaves the screen while recording (another app, screen lock), the recording is dropped with a notice, not sent.
- Per-account limit of 30 transcriptions per 10 minutes, to cap cost if something loops.
- A transcript of only "Thank you" is dropped as a silence phrase, even if spoken.

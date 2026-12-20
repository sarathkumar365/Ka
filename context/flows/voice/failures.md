# Voice: failure cases

Part of the [voice](index.md) flow.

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

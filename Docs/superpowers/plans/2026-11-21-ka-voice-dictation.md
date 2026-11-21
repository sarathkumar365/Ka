# Voice Dictation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A mic button in the chat composer records speech on the phone, the server transcribes it with OpenAI, and the transcript is sent to Ka as the user message.

**Architecture:** A new `voice` family: `server/voice/` (transcriber and transcript cleaning), `server/api/voice.py` (`POST /api/voice/transcribe`), and `ui/src/features/voice/` (recorder, dictation state, mic button). The browser records one clip with `MediaRecorder`, uploads it, and passes the returned text to the existing `send()` in `ChatPage`, so the chat flow does not change. A later live mode adds `server/voice/realtime.py` and `ui/src/features/voice/live*` beside these files.

**Tech Stack:** FastAPI, `openai` Python SDK (`audio.transcriptions.create`), Pydantic, pytest; React 19, `MediaRecorder`, Screen Wake Lock API, vitest.

**Spec:** `Docs/superpowers/specs/2026-11-21-voice-dictation-design.md`

## Global Constraints

- Flag name `voice`, description "Mic button in chat: speak a message to Ka", default off; every route 404s while it is off.
- Config block `voice:` with `provider: openai`, `model: "gpt-4o-mini-transcribe"`, optional `base_url`, optional `language`; key from `OPENAI_API_KEY` only.
- Endpoint `POST /api/voice/transcribe`, multipart field `audio`; response `{"text": str}`.
- Max clip on the phone 120 s; max upload 10 MB (`MAX_AUDIO = 10 * 1024 * 1024`); clips shorter than 1 s are never uploaded; server rejects bodies under 1 KB.
- Accepted types (codec parameters stripped): `audio/mp4`, `audio/x-m4a`, `audio/m4a`, `audio/webm`, `audio/mpeg`, `audio/wav`; file name sent to OpenAI is `voice.mp4`, `voice.m4a`, `voice.webm`, `voice.mp3` or `voice.wav` to match.
- Hint sent to the model: `HINT = "The speaker is talking to Ka, their personal assistant, about their life, work and money."` No personal or finance data in the hint.
- Limit: 30 transcriptions per account per 10 minutes, then 429 "Too many voice messages. Wait a few minutes."
- Audio and transcript text never go to disk, logs or traces. Log lines carry only size, type and seconds taken.
- Placeholder copy: `Listening 0:07` (m:ss), `Transcribing`, then existing copy. Notices: see Task 3.
- Python: ruff line length 100, type hints, Pydantic `extra="forbid"`. Commits `feat|fix|docs|test`, no Claude trailers (owner rule), noreply author.
- When a flow's code changes, its `context/flows/` doc changes in the same commit (use the `flow-docs` skill).

## Review Focus

1. **iOS records `audio/mp4` and a blob arrives empty without a timeslice.** Expect a non-empty upload with `voice.mp4` as the file name. Pinned in Task 3 (`pickMime` order, `start(1000)` timeslice) and Task 1 (`file_name_for("audio/mp4;codecs=mp4a.40.2") == "voice.mp4"`).
2. **Silence or road noise comes back as "Thank you for watching."** Expect nothing sent and the notice "Didn't catch that." Pinned in Task 1 (`clean_transcript`) and Task 2 (422 test).
3. **The screen locks or the person switches app mid-recording.** Expect the recording dropped with a notice, mic released, nothing sent. Pinned in Task 3 (`dictation` reducer `interrupted` action).
4. **The upload fails on a weak signal.** Expect the clip kept and the mic to retry it once tapped. Pinned in Task 3 (reducer `failed` keeps the blob and `retry` reuses it).
5. **A tap while Ka is still answering, or a chat switch while transcribing.** Expect the mic disabled while busy, and an in-flight upload aborted with nothing sent to the new chat. Pinned in Task 4 (manual check list) and Task 3 (`reset` action).

---

### Task 1: Transcriber, transcript cleaning, config and flag

**Files:**
- Create: `server/voice/__init__.py` (empty), `server/voice/transcribe.py`, `server/voice/clean.py`
- Modify: `server/flags.py` (add `voice`), `server/config.py` (add `VoiceConfig`, `Config.voice`), `config.example.yaml` (flag `voice: false` and a commented `voice:` block)
- Test: `tests/voice/__init__.py`, `tests/voice/test_voice_core.py`

**Interfaces:**
- Produces:
  - `server.config.VoiceConfig(provider: Literal["openai"] = "openai", model: str = "gpt-4o-mini-transcribe", base_url: str | None = None, language: str | None = None)`, frozen, `extra="forbid"`; `Config.voice: VoiceConfig = VoiceConfig()`.
  - `server.voice.transcribe.TranscribeError(Exception)`: message is safe to show the person.
  - `server.voice.transcribe.Transcriber` Protocol: `transcribe(self, audio: bytes, mime: str) -> str`.
  - `server.voice.transcribe.ACCEPTED: dict[str, str]` base type to file name.
  - `server.voice.transcribe.file_name_for(mime: str) -> str | None`: strips `;...` and case, returns `None` when not accepted.
  - `server.voice.transcribe.OpenAITranscriber(cfg: VoiceConfig, api_key: str, client=None)`.
  - `server.voice.transcribe.build_transcriber(cfg: VoiceConfig, env: Mapping[str, str] = os.environ) -> Transcriber`: raises `TranscribeError("OPENAI_API_KEY not set")`.
  - `server.voice.clean.clean_transcript(text: str) -> str | None`.

- [ ] **Step 1: Write the failing tests**

```python
from server.config import VoiceConfig
from server.voice.clean import clean_transcript
from server.voice.transcribe import HINT, OpenAITranscriber, TranscribeError, file_name_for


def test_silence_phrases_and_empty_text_are_dropped():
    for text in ["", "  ", "...", "Thank you.", "thanks for watching!", "Thank you for watching",
                 "Please subscribe.", " you "]:
        assert clean_transcript(text) is None, text
    assert clean_transcript("  How much did I spend on food?  ") == "How much did I spend on food?"
    assert clean_transcript("Thank you, now add milk to my list.") == (
        "Thank you, now add milk to my list."
    )


def test_file_name_follows_recorded_type():
    assert file_name_for("audio/mp4;codecs=mp4a.40.2") == "voice.mp4"
    assert file_name_for("audio/webm;codecs=opus") == "voice.webm"
    assert file_name_for("AUDIO/X-M4A") == "voice.m4a"
    assert file_name_for("audio/ogg;codecs=opus") is None
    assert file_name_for("text/plain") is None


class FakeClient:
    def __init__(self, result=None, error=None):
        self.calls, self.result, self.error = [], result, error
        self.audio = self
        self.transcriptions = self

    def create(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return self.result


def test_openai_transcriber_sends_named_file_model_and_hint():
    client = FakeClient(result=type("R", (), {"text": " Hello Ka "})())
    t = OpenAITranscriber(VoiceConfig(language="en"), "k", client=client)
    assert t.transcribe(b"x" * 2000, "audio/mp4") == " Hello Ka "
    call = client.calls[0]
    assert call["model"] == "gpt-4o-mini-transcribe"
    assert call["file"][0] == "voice.mp4" and call["file"][2] == "audio/mp4"
    assert call["prompt"] == HINT and call["language"] == "en"


def test_provider_error_becomes_readable_transcribe_error():
    import httpx
    import openai

    err = openai.APIConnectionError(request=httpx.Request("POST", "https://x"))
    t = OpenAITranscriber(VoiceConfig(), "k", client=FakeClient(error=err))
    try:
        t.transcribe(b"x" * 2000, "audio/webm")
    except TranscribeError as e:
        assert "transcription" in str(e).lower()
    else:
        raise AssertionError("expected TranscribeError")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/voice -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'server.voice'`

- [ ] **Step 3: Add the flag and config**

`FLAGS["voice"] = FlagInfo("Mic button in chat: speak a message to Ka")`. `VoiceConfig` as in Interfaces; `Config.voice: VoiceConfig = VoiceConfig()`. In `config.example.yaml` add `voice: false` under flags and, commented, `# voice: {provider: openai, model: "gpt-4o-mini-transcribe", language: en}  # OPENAI_API_KEY; base_url can point at a local OpenAI-compatible Whisper server later`.

- [ ] **Step 4: Implement `server/voice/clean.py`**

`SILENCE = {"thank you", "thanks", "thank you for watching", "thanks for watching", "thank you so much for watching", "please subscribe", "you", "bye"}`. Normalise by lowercasing, stripping whitespace and the characters `.!?,…`, and collapsing spaces; return `None` when the normalised text is empty or in `SILENCE`, else the stripped original. Only a whole-transcript match drops text.

- [ ] **Step 5: Implement `server/voice/transcribe.py`**

`OpenAITranscriber` builds `openai.OpenAI(base_url=cfg.base_url, api_key=api_key, timeout=30, max_retries=1)` unless a client is passed, and calls `client.audio.transcriptions.create(model=cfg.model, file=(name, audio, base_mime), prompt=HINT)` (default JSON response; return `.text`), adding `language=` only when set. An unaccepted type raises `TranscribeError("Unsupported audio type.")`. Map `openai.RateLimitError` with code `insufficient_quota` to "OpenAI has no credits left for transcription.", other `openai.APIError`s to "Voice transcription failed. Try again." Log `log.info("transcribed %d bytes %s in %.1fs", ...)` with no text.

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/voice -v && uv run ruff check server/voice tests/voice`
Expected: 4 passed; ruff `All checks passed!`

- [ ] **Step 7: Commit**

```bash
git add server/voice server/flags.py server/config.py config.example.yaml tests/voice
git commit -m "feat: voice transcriber and transcript cleaning behind flag voice"
```

### Task 2: `POST /api/voice/transcribe`, limits, flow doc

**Files:**
- Create: `server/api/voice.py`, `context/flows/voice/index.md`
- Modify: `server/api/app.py` (router, `UPLOAD_PATHS`, `app.state.transcriber_factory`), `context/index.md` (new row), `context/flows/flags.md` (gate table unchanged; flag listed if the doc lists names), `context/flows/config.md` (one paragraph on `voice:`)
- Test: `tests/api/test_voice.py`

**Interfaces:**
- Consumes: Task 1 `build_transcriber`, `Transcriber`, `TranscribeError`, `file_name_for`, `clean_transcript`, `MAX_AUDIO` (define in `server/api/voice.py`).
- Produces:
  - `create_app(..., transcriber_factory: Callable[[Config], Transcriber] | None = None)`; default `lambda cfg: build_transcriber(cfg.voice)`; stored on `app.state.transcriber_factory`.
  - Route `POST /api/voice/transcribe` (`Depends(require_flag("voice"))`), form field `audio: UploadFile`. Responses: 200 `{"text"}`; 400 "Unsupported audio type." / "The recording is empty."; 413 "The recording is too long."; 422 "Didn't catch that."; 429 limit copy; 502 `TranscribeError` text; 503 "OPENAI_API_KEY not set".

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from fastapi.testclient import TestClient

from server.agent.adapters.fake import FakeAdapter
from server.api.app import create_app
from server.voice.transcribe import TranscribeError
from tests.conftest import add_account

CLIP = ("audio", ("voice.mp4", b"\0" * 4096, "audio/mp4"))


@pytest.fixture
def cfg(ctx):  # overrides tests/api/conftest.py: make_client builds from this flagged copy
    return ctx.config.model_copy(update={"flags": {"voice": True}})


class Fixed:
    def __init__(self, text="What did I spend on fuel?", error=None):
        self.text, self.error, self.calls = text, error, 0

    def transcribe(self, audio, mime):
        self.calls += 1
        if self.error:
            raise self.error
        return self.text


def test_route_is_hidden_while_flag_off(cfg):
    off = cfg.model_copy(update={"flags": {}})
    c = TestClient(create_app(off, lambda: FakeAdapter([])), base_url="http://localhost")
    c.cookies.set("ka_session", add_account(off))
    assert c.post("/api/voice/transcribe", files=[CLIP]).status_code == 404


def test_transcript_comes_back_and_silence_is_refused(make_client):
    ok = make_client(transcriber_factory=lambda _c: Fixed())
    assert ok.post("/api/voice/transcribe", files=[CLIP]).json() == {
        "text": "What did I spend on fuel?"
    }
    quiet = make_client(transcriber_factory=lambda _c: Fixed(text="Thank you for watching!"))
    r = quiet.post("/api/voice/transcribe", files=[CLIP])
    assert r.status_code == 422 and r.json()["detail"] == "Didn't catch that."


def test_bad_uploads_and_provider_errors_are_readable(make_client):
    t = Fixed(error=TranscribeError("Voice transcription failed. Try again."))
    c = make_client(transcriber_factory=lambda _c: t)
    assert c.post("/api/voice/transcribe",
                  files=[("audio", ("a.ogg", b"\0" * 4096, "audio/ogg"))]).status_code == 400
    assert c.post("/api/voice/transcribe",
                  files=[("audio", ("a.mp4", b"\0" * 10, "audio/mp4"))]).status_code == 400
    assert t.calls == 0  # refused before any paid call
    r = c.post("/api/voice/transcribe", files=[CLIP])
    assert r.status_code == 502 and r.json()["detail"] == "Voice transcription failed. Try again."


def test_thirty_first_clip_in_ten_minutes_is_refused(make_client):
    c = make_client(transcriber_factory=lambda _c: Fixed())
    codes = [c.post("/api/voice/transcribe", files=[CLIP]).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/api/test_voice.py -v`
Expected: FAIL (404 on every call, or `unexpected keyword argument 'transcriber_factory'`)

- [ ] **Step 3: Implement `server/api/voice.py` and wire it in `app.py`**

Order in the handler: flag dependency, limiter (`LoginLimiter(30, timedelta(minutes=10))` kept in `request.app.state.limits["voice"]`, key `user_id`, counted with `allow`), type check with `file_name_for(audio.content_type)`, read at most `MAX_AUDIO + 1` bytes, size checks (`< 1024` → 400 empty, `> MAX_AUDIO` → 413), then `transcriber_factory(request.state.cfg)` (a `TranscribeError` from building → 503) and `transcribe` in `anyio.to_thread.run_sync` (a `TranscribeError` → 502), then `clean_transcript` (`None` → 422). Add `"/api/voice/transcribe": MAX_AUDIO + 64 * 1024` to `UPLOAD_PATHS`, so oversized bodies get 413 before spooling. Add `voice` to the router tuple.

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/api/test_voice.py tests/api/test_flags.py -v`
Expected: all passed

- [ ] **Step 5: Write `context/flows/voice/index.md` with the `flow-docs` skill**

Sections in the house style: Summary (family of voice input; dictation today; live mode later in the same folder), a mermaid sequence (Browser → `POST /api/voice/transcribe` → transcriber → OpenAI → `{"text"}` → `POST /api/chat`), Worked example (spoken "what did I spend on fuel last week", 9 s clip, `audio/mp4`), Why this way (batch over browser recognition and live; chat flow untouched; per-recording mic; hint has no finance data; audio goes to OpenAI even in private chats, owner's call), Failure cases table (every response code from Interfaces plus the client notices from Task 3), Source line, Interview questions link left out (no interview file yet). Add the `context/index.md` row: `| voice | flows/voice/index.md | server/voice/*, server/api/voice.py, ui/src/features/voice/*, ui/src/features/chat/{Composer,ChatPage}.tsx |`. Add the `voice:` paragraph to `config.md`.

- [ ] **Step 6: Lint, full tests, commit**

Run: `uv run ruff check . && uv run pytest -q`
Expected: `All checks passed!`; all tests pass

```bash
git add server/api/voice.py server/api/app.py tests/api/test_voice.py context
git commit -m "feat: POST /api/voice/transcribe with size, type and rate limits"
```

### Task 3: Recorder and dictation state (UI)

**Files:**
- Create: `ui/src/features/voice/recorder.ts`, `ui/src/features/voice/dictation.ts`, `ui/src/features/voice/useDictation.ts`
- Modify: `ui/src/lib/api.ts` (add `api.transcribe`)
- Test: `ui/src/features/voice/voice.test.ts`

**Interfaces:**
- Produces:
  - `pickMime(isSupported: (t: string) => boolean): string | undefined` — tries `['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm']` in that order.
  - `type Recording = { stop(): Promise<Blob>; cancel(): void }`; `startRecording(): Promise<Recording>` — `getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })`, `new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)`, `recorder.start(1000)`, requests a screen wake lock (ignore failure), and on stop or cancel stops every track and releases the wake lock.
  - `micError(e: unknown): string` — `NotAllowedError` → "Ka can't use the microphone. Allow it for this site in your browser settings."; `NotFoundError` → "No microphone found."; missing `navigator.mediaDevices` → "Voice needs the secure (https) address."; else "The microphone didn't start."
  - `type Dictation = { s: 'idle' } | { s: 'starting' } | { s: 'recording'; since: number } | { s: 'sending'; blob: Blob } | { s: 'failed'; blob: Blob; message: string }`
  - `type DictationAction = { t: 'start' } | { t: 'started'; at: number } | { t: 'stopped'; blob: Blob; ms: number } | { t: 'sent' } | { t: 'failed'; message: string } | { t: 'retry' } | { t: 'interrupted' } | { t: 'reset' }`
  - `dictate(d: Dictation, a: DictationAction): Dictation`
  - `MIN_MS = 1000`, `MAX_MS = 120_000`
  - `useDictation(onText: (text: string) => void, onNotice: (text: string) => void): { state: Dictation; seconds: number; toggle(): void; discard(): void }`
  - `api.transcribe(blob: Blob, signal?: AbortSignal): Promise<{ text: string }>` — `FormData` field `audio`, file name `voice` + extension from `blob.type`, 401 handled like `sendOnboarding`.

- [ ] **Step 1: Write the failing tests**

```ts
import { describe, expect, it } from 'vitest'
import { dictate, MIN_MS, type Dictation } from './dictation'
import { pickMime } from './recorder'

const blob = new Blob(['x'], { type: 'audio/mp4' })

describe('pickMime', () => {
  it('prefers mp4 (iOS), then opus webm', () => {
    expect(pickMime(() => true)).toBe('audio/mp4')
    expect(pickMime((t) => t.startsWith('audio/webm'))).toBe('audio/webm;codecs=opus')
    expect(pickMime(() => false)).toBeUndefined()
  })
})

describe('dictate', () => {
  const rec: Dictation = { s: 'recording', since: 0 }
  it('drops clips under a second instead of sending them', () => {
    expect(dictate(rec, { t: 'stopped', blob, ms: MIN_MS - 1 })).toEqual({ s: 'idle' })
    expect(dictate(rec, { t: 'stopped', blob, ms: MIN_MS })).toEqual({ s: 'sending', blob })
  })
  it('keeps the clip after a failed upload and retries the same clip', () => {
    const failed = dictate({ s: 'sending', blob }, { t: 'failed', message: 'offline' })
    expect(failed).toEqual({ s: 'failed', blob, message: 'offline' })
    expect(dictate(failed, { t: 'retry' })).toEqual({ s: 'sending', blob })
  })
  it('drops the recording when Ka leaves the screen, and reset clears any state', () => {
    expect(dictate(rec, { t: 'interrupted' })).toEqual({ s: 'idle' })
    expect(dictate({ s: 'sending', blob }, { t: 'reset' })).toEqual({ s: 'idle' })
  })
})
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd ui && npx vitest run src/features/voice`
Expected: FAIL, cannot resolve `./dictation`

- [ ] **Step 3: Implement `dictation.ts`, `recorder.ts` and `api.transcribe`**

`dictate` is a pure reducer; actions that do not fit the current state return it unchanged (for example `start` while `sending`).

- [ ] **Step 4: Implement `useDictation.ts`**

The hook owns the `Recording`, an `AbortController` for the upload, and a 1 s ticker for `seconds`. `toggle()`: idle → `startRecording`, then `started` (on error `onNotice(micError(e))` and `reset`); recording → `stop`, then `stopped`; failed → `retry`. While `sending`, it calls `api.transcribe`: on success `sent` and `onText(text)`; on `ApiError` 422 `onNotice("Didn't catch that.")` and `reset` (nothing to retry); on other errors `failed` with "Couldn't send the recording. Tap the mic to try again." At `MAX_MS` it stops on its own. A `visibilitychange` to hidden during `starting` or `recording` cancels, dispatches `interrupted` and calls `onNotice("Recording stopped when Ka left the screen.")`. Unmount cancels the recording and aborts the upload. `discard()` dispatches `reset`.

- [ ] **Step 5: Run tests and lint**

Run: `cd ui && npx vitest run src/features/voice && npm run lint`
Expected: 4 tests pass; oxlint finds no errors

- [ ] **Step 6: Commit**

```bash
git add ui/src/features/voice ui/src/lib/api.ts
git commit -m "feat: voice recorder and dictation state for the chat mic"
```

### Task 4: Mic in the composer, chat wiring, docs, device checks

**Files:**
- Create: `ui/src/features/voice/MicButton.tsx`
- Modify: `ui/src/lib/icons.tsx` (`mic` and `stop` shapes, 20px line style), `ui/src/features/chat/Composer.tsx`, `ui/src/features/chat/ChatPage.tsx`, `ui/src/features/chat/entityStyle.ts` (+ its test if a mode is added), `ui/src/styles.css`, `context/flows/voice/index.md`, `context/flows/chat/index.md`, `context/flows/chat/entity.md`, `context/decisions.md` (dated addendum)

**Interfaces:**
- Consumes: Task 3 `useDictation`, `Dictation`; `Settings.flags.voice` from `api.settings` (query key `keys.settings`).
- Produces:
  - `MicButton({ state, disabled, onToggle }: { state: Dictation; disabled: boolean; onToggle: () => void })` — `aria-label` "Speak a message" / "Stop and send" / "Try sending again"; `aria-pressed` while recording.
  - `Composer` gains `voice?: { state: Dictation; seconds: number; onToggle: () => void; onDiscard: () => void }`. The mic shows in the Send button's place while the text is empty; Send shows once there is text. While recording or sending the input is read-only.
  - `placeholderFor` gains the dictation state: recording → `Listening m:ss`; sending → `Transcribing`; failed → the failed message.
  - `entityMode` gains `listening` (recording or sending): reuse the `waiting` geometry (26 px ring with halo) so the entity shows Ka is busy.

- [ ] **Step 1: Wire it**

In `ChatPage`, read the flag with `useQuery({ queryKey: keys.settings, queryFn: api.settings })`; call `useDictation(send, (t) => dispatch({ type: 'error', message: t }))` (the existing `error` action adds a notice). Pass `voice` to `Composer` only when `flags.voice` is on. The mic is disabled while `busy`. Call `discard()` on chat switch (the `id` effect), so an upload started in one chat never posts into another.

- [ ] **Step 2: Build and lint**

Run: `cd ui && npx vitest run && npm run lint && npm run build`
Expected: all tests pass; oxlint finds no errors; `vite build` ends with `✓ built in`

- [ ] **Step 3: Check on desktop**

Turn on `voice: true` in `config.yaml`, run `uv run ka serve` and `cd ui && npm run dev`, and open `http://localhost:5173/chat` in a desktop browser (the in-app browser may not grant the mic; if it does not, use Chrome and say so in the report). Check: the mic shows with an empty box and Send with text; one tap shows `Listening 0:01` counting; tap again → `Transcribing` → your words as a bubble → Ka answers; a silent 3 s clip shows "Didn't catch that." and no bubble; a sub-second tap sends nothing; with the server stopped mid-upload the notice says to tap again, and the second tap after restarting sends the same clip; the mic is disabled while Ka answers; with the flag off there is no mic.

- [ ] **Step 4: Update docs with the `flow-docs` skill**

`voice/index.md`: add the UI half (states, copy, wake lock, mic released per recording, visibility drop) and a "Not verified here" list: iPhone home-screen app recording, mic prompt repeating per launch or per tap, wake lock in the home-screen app, car Bluetooth switching to call mode while recording. `chat/index.md`: one line under the composer section linking the voice flow. `entity.md`: the `listening` mode. `decisions.md`: "Voice addendum (2026-11-21)" with the spec's decisions in four bullets and the plan path.

- [ ] **Step 5: Commit**

```bash
git add ui/src context
git commit -m "feat: mic in the chat composer sends spoken messages to Ka"
```

- [ ] **Step 6: Owner checks on the iPhone (not automatable)**

Hand the owner this list and record the results in `voice/index.md` "Not verified here": add the app to the Home Screen over the tailnet URL; first tap asks for the mic; a 20 s message arrives with punctuation; a 60 s message with the phone untouched still arrives (wake lock); switching to Maps mid-recording drops it with the notice; with the car's Bluetooth on, music resumes after sending; a second tap after reopening the app asks for the mic again or not. If the prompt repeats on every tap, the follow-up is to keep one stream open per screen visit (a change to `recorder.ts` only).

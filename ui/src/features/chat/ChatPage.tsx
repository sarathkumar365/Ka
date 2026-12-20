import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, errorText, keys } from '../../lib/api'
import { Button, IconButton, Loading, Notice } from '../../core'
import { S } from '../../lib/strings'
import { newClientId } from '../../lib/ids'
import { streamChat } from '../../lib/stream'
import { ApprovalCard } from './ApprovalCard'
import { SentAttachments } from './AttachmentChips'
import { attachWhileDictating, filesFrom, MAX_ATTACHMENTS, useAttachments, useClearOnChatChange, useHeldDictation } from './attachments'
import { Composer } from './Composer'
import { followGrowth, nearBottom } from './follow'
import { emptyState, HEADLINE } from './emptyState'
import { Feedback } from './Feedback'
import { ReplyActions } from './ReplyActions'
import { Entity } from './Entity'
import { entityMode } from './entityStyle'
import { Markdown } from './Markdown'
import { afterSend, changes, NO_CHOICE, type Choice } from './modelChoice'
import { ModelPicker } from './ModelPicker'
import { editable, fromHistory, initialState, reduce, type AttachmentRef, type ChatItem, type Phase } from './state'
import { ToolLine } from './ToolLine'
import { layout } from './activity'
import { ActivityRow } from './ActivityRow'
import { usePacedText } from './usePacedText'
import type { Dictation } from '../voice/dictation'
import { useDictation } from '../voice/useDictation'

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

/** What dictation says, if anything: the clock while listening, then transcribing or the failure. */
function voiceText(voice: Dictation | undefined, seconds: number): string | null {
  if (voice?.s === 'starting' || voice?.s === 'recording') return S.composer.listening(clock(seconds))
  if (voice?.s === 'sending') return S.composer.transcribing
  if (voice?.s === 'failed') return voice.message
  return null
}

/** The box is not a status line: Ka's work shows in the activity row; only dictation and a
 *  pending approval change what the box says. While listening it is blank: the wave is drawn
 *  there, and the hidden status line reads the clock instead (owner, 19 Dec). */
function placeholderFor(phase: Phase, hasItems: boolean, voice?: Dictation, seconds = 0): string {
  if (phase === 'idle' && voice) {
    if (voice.s === 'starting' || voice.s === 'recording') return ''
    const said = voiceText(voice, seconds)
    if (said) return said
  }
  if (phase === 'waiting') return S.composer.waiting
  return hasItems ? S.composer.reply : S.composer.empty
}

/** a user row being edited: sending replaces it and everything after it (design: edit keeps attachments) */
type Editing = { index: number; messageId: number; attachments?: AttachmentRef[]; chat: string | null }

/** A reply: paced word by word while it streams; `aria-busy` until it is done (no live region on
 *  growing text: the status line says once that Ka replied). */
function Answer({ text, arriving }: { text: string; arriving: boolean }) {
  return (
    <div aria-busy={arriving}>
      <Markdown text={usePacedText(text, arriving)} arriving={arriving} />
    </div>
  )
}

export function ChatPage() {
  const { id } = useParams()
  const nav = useNavigate()
  const qc = useQueryClient()
  const { data: onboarding } = useQuery({ queryKey: keys.onboarding, queryFn: api.onboardingStatus, retry: false })
  const { data: settings } = useQuery({ queryKey: keys.settings, queryFn: api.settings })
  const voiceOn = settings?.voice_ready === true
  const { data: models } = useQuery({ queryKey: keys.models, queryFn: api.models })
  const [stored, setStored] = useState<Choice>(NO_CHOICE) // the open chat's choice on the server
  const [choice, setChoice] = useState<Choice>(NO_CHOICE) // the picker's, until the next send carries it
  const [state, dispatch] = useReducer(reduce, initialState)
  const [loading, setLoading] = useState(false) // history of the opened chat is on its way
  const abort = useRef<AbortController | null>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const thread = useRef<HTMLDivElement>(null)
  const following = useRef(true)
  const jump = useRef(true) // a freshly loaded chat opens at its end with no glide
  const lastTop = useRef(0)
  const [replied, setReplied] = useState(false) // the status line says it once per answer
  const loaded = useRef<string | null>(null) // conversation the screen currently shows
  const [typing, setTyping] = useState(false) // composer focused on the empty home: the entity becomes its border
  const [base, setBase] = useState(0) // items that came with the loaded history: they appear without the reveal

  useEffect(() => () => abort.current?.abort(), [])

  // Load a chat's history from the server. `notice` stays under it: a refused edit reloads the
  // chat so the screen matches the database again, then keeps the error in view.
  const openChat = useCallback(
    (chatId: string, notice?: string) => {
      let cancelled = false
      setLoading(true)
      api.conversation(chatId).then(
        (c) => {
          if (cancelled || loaded.current !== chatId) return // another chat opened meanwhile: never load over it
          setLoading(false)
          const items = fromHistory(c.items)
          setBase(items.length)
          const kept = { model: c.model, effort: c.effort }
          setStored(kept)
          setChoice(kept)
          following.current = jump.current = true
          lastTop.current = 0
          dispatch({ type: 'load', conversationId: chatId, items, notice })
        },
        () => {
          if (cancelled || loaded.current !== chatId) return // another chat opened meanwhile: never load over it
          setLoading(false)
          if (notice) dispatch({ type: 'error', message: notice }) // the error still shows
          else nav('/chat', { replace: true })
        },
      )
      return () => {
        cancelled = true
      }
    },
    [nav],
  )

  useEffect(() => {
    if ((id ?? null) === loaded.current) return
    abort.current?.abort()
    setReplied(false)
    loaded.current = id ?? null
    if (!id) {
      setLoading(false) // a chat that was still loading must not leave the new one busy
      setBase(0)
      setStored(NO_CHOICE)
      setChoice(NO_CHOICE)
      following.current = jump.current = true
      lastTop.current = 0
      return dispatch({ type: 'load', conversationId: null, items: [] })
    }
    return openChat(id)
  }, [id, openChat])

  // Follow the stream only while the reader is at the end; scrolling up to read stops it.
  const toEnd = useCallback(() => {
    const el = scroller.current
    if (!el || !following.current) return
    el.scrollTo({ top: el.scrollHeight, behavior: jump.current ? 'auto' : 'smooth' })
    jump.current = false
  }, [])
  useEffect(() => toEnd(), [state.items, state.phase, toEnd])
  useEffect(() => {
    if (!scroller.current || !thread.current) return
    return followGrowth(scroller.current, thread.current, () => following.current)
  }, [])

  const tooMany = useCallback(
    () => dispatch({ type: 'error', message: S.tooManyFiles(MAX_ATTACHMENTS) }),
    [],
  )
  const files = useAttachments(tooMany)
  const { refs: readyRefs, clear: clearFiles } = files
  const adoptFiles = useClearOnChatChange(id, clearFiles)

  // words to put in the box: a dictated message that could not be sent, or the message being edited
  const [fill, setFill] = useState<{ text: string; key: number }>()
  const [editing, setEditing] = useState<Editing | null>(null)
  if (editing && editing.chat !== (id ?? null)) {
    setEditing(null) // switching chats ends the edit; set during render, no paint with the strip
    setFill({ text: '', key: (fill?.key ?? 0) + 1 })
  }
  const startEdit = (index: number, it: Extract<ChatItem, { kind: 'user' }> & { messageId: number }) => {
    setEditing({ index, messageId: it.messageId, attachments: it.attachments, chat: id ?? null })
    setFill({ text: it.text, key: Date.now() })
  }
  const cancelEdit = () => {
    setEditing(null)
    setFill({ text: '', key: Date.now() })
  }

  const takeHeld = useRef<() => string | null>(() => null)
  const send = useCallback(
    (typed: string) => {
      following.current = true
      // spoken words still waiting for uploads go with this message, not after it as a second send
      const waiting = takeHeld.current()
      const text = waiting ? (typed ? `${waiting} ${typed}` : waiting) : typed
      // an edit changes the text only: the row's own files go again, picked ones wait for the next message
      const attachments = editing ? (editing.attachments ?? []) : readyRefs
      setReplied(false)
      if (editing) {
        setEditing(null)
        setBase((b) => Math.min(b, editing.index)) // the replacement row opens like any new one
        dispatch({ type: 'edit', index: editing.index, text, attachments })
      } else {
        clearFiles()
        dispatch({ type: 'send', text, attachments })
      }
      const ctl = new AbortController()
      abort.current = ctl
      let claimed = false // the server took the message: a later error leaves the edit in place
      const sent = models ? changes(models, stored, choice) : {}
      streamChat(
        {
          conversation_id: state.conversationId,
          text,
          client_id: newClientId(),
          ...(attachments.length ? { attachments: attachments.map((a) => a.id) } : {}),
          ...(editing ? { edit_of: editing.messageId } : {}),
          ...sent,
        },
        (e) => {
          if (e.type === 'answer') setReplied(true)
          if (e.type === 'conversation') {
            claimed = true
            loaded.current = e.id
            adoptFiles(e.id)
            setStored(afterSend(stored, sent)) // the turn claim saved it with the message
          }
          dispatch(e)
          if (e.type === 'conversation' && !state.conversationId) nav(`/chat/${e.id}`, { replace: true })
          if (e.type === 'done') qc.invalidateQueries({ queryKey: keys.conversations })
        },
        ctl.signal,
      ).catch((err) => {
        // aborted only by leaving the chat or the page (there is no Stop): the next open reloads it
        if (ctl.signal.aborted) return
        if (editing && !claimed && state.conversationId) {
          // a refused or failed edit: the page already dropped rows the database still has; the
          // reload puts them back, the edited words go back in the box (the composer cleared them)
          openChat(state.conversationId, errorText(err))
          setFill({ text, key: Date.now() })
        } else dispatch({ type: 'error', message: errorText(err) })
      })
    },
    [state.conversationId, nav, qc, readyRefs, clearFiles, adoptFiles, choice, stored, models, editing, openChat],
  )

  // a dictated message waits for files still uploading (KA-052); a failed one keeps the words
  const sendLive = useRef(send)
  useEffect(() => {
    sendLive.current = send
  })
  const held = useHeldDictation(
    id,
    files.uploading,
    files.failed,
    useCallback((text: string) => sendLive.current(text), []),
    useCallback((text: string) => {
      setFill({ text, key: Date.now() })
      dispatch({ type: 'error', message: S.heldUploadFailed })
    }, []),
  )
  useEffect(() => {
    takeHeld.current = held.take
  }, [held.take])
  const dictation = useDictation(held.onText, (message) => dispatch({ type: 'error', message }))
  const { discard } = dictation
  // a clip from one chat must never post into the next one
  useEffect(() => discard(), [id, discard])
  const dictating = dictation.state.s !== 'idle'

  const decide = (approvalId: string, approve: boolean) => {
    dispatch({ type: 'decide', approvalId, approve })
    api.answerApproval(approvalId, approve).catch(() =>
      dispatch({ type: 'error', message: S.approvalGone }),
    )
  }

  const busy = state.phase !== 'idle' || loading
  const [dropping, setDropping] = useState(false)
  const canDrop = attachWhileDictating(dictation.state.s)
  const empty = state.items.length === 0
  // only a turn's last assistant text is its answer; text before a tool call is not rated
  const isAnswer = (i: number) => {
    for (let j = i + 1; j < state.items.length; j++) {
      const k = state.items[j].kind
      if (k === 'user') return true
      if (k === 'assistant') return false
    }
    return state.phase === 'idle'
  }
  const row = (it: ChatItem, i: number) => {
    switch (it.kind) {
      case 'user':
        return (
          <div className="user">
            <div className="c-bubble">
              {it.attachments?.length ? <SentAttachments items={it.attachments} /> : null}
              {it.text}
            </div>
            {editable(it) && !busy && (
              <IconButton size="sm" icon="edit" label={S.editMessage} onClick={() => startEdit(i, it)} />
            )}
          </div>
        )
      case 'tool':
        return <ToolLine name={it.name} args={it.args} result={it.result} />
      case 'approval':
        return (
          <ApprovalCard
            summary={it.summary}
            diff={it.diff}
            decision={it.decision}
            onDecide={(a) => decide(it.approvalId, a)}
          />
        )
      case 'notice':
        return (
          <Notice role="alert">{it.text}</Notice>
        )
      case 'assistant':
        return (
          <>
            <Answer text={it.text} arriving={it.status === 'arriving'} />
            {isAnswer(i) && it.status === 'done' && (
              <ReplyActions text={it.text}>
                {it.messageId !== undefined && (
                  <Feedback key={it.messageId} messageId={it.messageId} initial={it.feedback ?? {}} />
                )}
              </ReplyActions>
            )}
          </>
        )
    }
  }
  const rows = layout(state.items, state.phase)
  // while Ka works the hidden status line reads the activity row's step; else the approval ask or dictation's words
  const working = rows.findLast((r) => r.kind === 'activity' && r.running)
  const status =
    working?.kind === 'activity'
      ? working.status
      : state.phase === 'waiting'
        ? S.composer.waiting
        : (voiceText(dictation.state, dictation.seconds) ?? (replied ? S.replied : ''))
  return (
    <div
      className="chat"
      data-busy={state.phase === 'thinking' || state.phase === 'searching'}
      data-typing={typing}
      data-dropping={dropping}
      data-picker={models?.enabled === true}
      // a file dragged anywhere on the chat attaches, like the paperclip; not while Ka answers
      onDragOver={(e) => {
        if (busy || !canDrop || !e.dataTransfer.types.includes('Files')) return
        e.preventDefault()
        setDropping(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDropping(false)
      }}
      onDrop={(e) => {
        setDropping(false)
        if (busy || !canDrop) return
        const picked = filesFrom(e.dataTransfer)
        if (!picked.length) return
        e.preventDefault()
        files.pick(picked)
      }}
    >
      <Entity
        mode={entityMode(state.phase, !empty, typing, dictating && dictation.state.s !== 'failed')}
      />
      <div
        className="msgs"
        ref={scroller}
        // a new row opens from 0px, so scroll again once it has its full height
        onScroll={(e) => {
          const el = e.currentTarget
          // only an upward move unfollows: a smooth scroll in flight passes through mid positions
          if (el.scrollTop < lastTop.current - 2) following.current = nearBottom(el)
          else if (nearBottom(el)) following.current = true
          lastTop.current = el.scrollTop
        }}
        onAnimationEnd={(e) => {
          if ((e.target as HTMLElement).classList.contains('reveal')) toEnd()
        }}
      >
        <div className="thread" ref={thread}>
          {rows.map((r) =>
            r.kind === 'item' ? (
              // new rows open from 0fr to 1fr and fade in (design: 380ms var(--E), opacity 220ms)
              // a reply only fades: a height animation while its text grows makes it jump (KA-064)
              <div key={r.index} className={r.index < base ? undefined : r.item.kind === 'assistant' ? 'fade' : 'reveal'}>
                <div>{row(r.item, r.index)}</div>
              </div>
            ) : (
              // keyed on the turn: the first step arriving must not remount the row and blink its Ring
              <div key={`act-${r.turn}`} className="reveal">
                <div>
                  <ActivityRow steps={r.steps} running={r.running} status={r.status} />
                </div>
              </div>
            ),
          )}
          {loading && state.items.length === 0 && <Loading />}
        </div>
      </div>
      {empty && !busy && !dictating && (
        <div className="empty">
          {emptyState(onboarding) === 'setup' ? (
            <>
              <div className="lead" style={{ color: 'var(--t1)' }}>
                {S.setup.title}
              </div>
              <div className="sub" style={{ maxWidth: 420 }}>
                {S.setup.body}
              </div>
              <Button kind="primary" onClick={() => nav('/onboarding')}>
                {S.setup.action}
              </Button>
            </>
          ) : (
            <div style={{ color: 'var(--t2)' }}>{HEADLINE}</div>
          )}
        </div>
      )}
      {/* screen readers hear Ka's current step (the activity row's status) or dictation's words */}
      <div className="vh" role="status">
        {status}
      </div>
      <ModelPicker list={models} choice={choice} onChange={setChoice} disabled={busy} />
      <Composer
        disabled={busy}
        onSend={send}
        docked={state.phase !== 'searching' && (!empty || busy || dictating)}
        placeholder={placeholderFor(state.phase, !empty, dictation.state, dictation.seconds)}
        chrome={!empty || busy || dictating ? 'on' : typing ? 'off' : 'dim'}
        onFocusChange={setTyping}
        voice={
          voiceOn
            ? {
                state: dictation.state,
                onToggle: dictation.toggle,
                onDiscard: discard,
                level: dictation.level,
              }
            : undefined
        }
        fill={fill}
        strip={editing ? { label: S.editing, onCancel: cancelEdit } : undefined}
        // an edit re-sends the row's own files; picking new ones waits until it is done
        attach={editing ? undefined : {
          items: files.items,
          onPick: files.pick,
          onRemove: files.remove,
          blocked: files.uploading || files.failed,
          ready: files.refs.length,
        }}
      />
    </div>
  )
}

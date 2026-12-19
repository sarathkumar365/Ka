import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, errorText, keys } from '../../lib/api'
import { Icon } from '../../lib/icons'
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
import { editable, initialState, pendingReply, reduce, type AttachmentRef, type ChatItem, type Phase } from './state'
import { ThinkingRing } from './ThinkingRing'
import { ToolLine } from './ToolLine'
import { useTypewriter } from './useTypewriter'
import type { Dictation } from '../voice/dictation'
import { useDictation } from '../voice/useDictation'

/** The composer doubles as the status line while Ka works (design: Thinking, Searching). */
const RUNNING: Record<string, string> = {
  finance_search_transactions: 'Searching transactions',
  finance_sum_transactions: 'Adding up transactions',
  finance_summary: 'Looking at your spending',
  finance_list_statements: 'Listing statements',
  profile_search_conversations: 'Searching past chats',
  profile_work_history: 'Reading your jobs',
  profile_get: 'Reading your profile',
  jobs_find_postings: 'Searching job postings',
  finance_coverage: 'Checking which dates the data covers',
  profile_propose_change: 'Preparing a change',
  propose_memory: 'Preparing a memory',
  remember: 'Preparing a memory',
  finance_import_statement: 'Preparing a statement import',
  files_read: 'Reading a file',
  files_search: 'Searching a file',
  // names before the finance_ prefix, still in older saved chats
  search_transactions: 'Searching transactions',
  sum_transactions: 'Adding up transactions',
  list_statements: 'Listing statements',
  import_statement: 'Preparing a statement import',
}

const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

function placeholderFor(phase: Phase, hasItems: boolean, tool?: string, voice?: Dictation, seconds = 0): string {
  if (phase === 'idle' && voice) {
    if (voice.s === 'starting' || voice.s === 'recording') return `Listening ${clock(seconds)}`
    if (voice.s === 'sending') return 'Transcribing'
    if (voice.s === 'failed') return voice.message
  }
  if (phase === 'thinking') return 'Thinking'
  if (phase === 'searching') return (tool && RUNNING[tool]) || 'Working'
  if (phase === 'waiting') return 'Answer yes or no above' // the box cannot send until then
  return hasItems ? 'Reply or ask something else' : 'Ask Ka anything'
}

/** a user row being edited: sending replaces it and everything after it (design: edit keeps attachments) */
type Editing = { index: number; messageId: number; attachments?: AttachmentRef[]; chat: string | null }

function Answer({ text, animate }: { text: string; animate: boolean }) {
  return <Markdown text={useTypewriter(text, animate)} />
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
  const live = useRef(false) // an answer arrived in this session, so type it out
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
          const items: ChatItem[] = c.items.map((i) => {
            if (i.kind === 'tool') return { ...i, result: i.result ?? undefined }
            if (i.kind === 'assistant') return { kind: 'assistant', text: i.text, messageId: i.id, feedback: i.feedback }
            return { kind: 'user', text: i.text, messageId: i.id, ...(i.attachments?.length ? { attachments: i.attachments } : {}) }
          })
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
    live.current = false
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
    () => dispatch({ type: 'error', message: `Up to ${MAX_ATTACHMENTS} files per message.` }),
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
          if (e.type === 'answer') live.current = true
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
      dispatch({ type: 'error', message: "A file didn't upload. Your words are in the box." })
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
      dispatch({ type: 'error', message: 'That approval is no longer open.' }),
    )
  }

  const busy = state.phase !== 'idle' || loading
  const [dropping, setDropping] = useState(false)
  const canDrop = attachWhileDictating(dictation.state.s)
  const empty = state.items.length === 0
  const lastTool = state.items.findLast((i): i is Extract<ChatItem, { kind: 'tool' }> => i.kind === 'tool')?.name
  const lastAssistant = state.items.findLastIndex((i) => i.kind === 'assistant')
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
            <div>
              {it.attachments?.length ? <SentAttachments items={it.attachments} /> : null}
              {it.text}
            </div>
            {editable(it) && !busy && (
              <button type="button" className="edit-msg" aria-label="Edit message" onClick={() => startEdit(i, it)}>
                <Icon name="edit" size={16} />
              </button>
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
          <div className="notice" role="alert">
            {it.text}
          </div>
        )
      case 'assistant':
        return (
          <>
            <Answer text={it.text} animate={live.current && i === lastAssistant} />
            {isAnswer(i) && (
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
  return (
    <div
      className="chat col"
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
        mode={entityMode(
          state.phase,
          !empty,
          typing,
          dictating && dictation.state.s !== 'failed',
          pendingReply(state.items, state.phase),
        )}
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
        <div ref={thread}>
          {state.items.map((it, i) => (
            // new rows open from 0fr to 1fr and fade in (design: 380ms var(--E), opacity 220ms)
            <div key={i} className={i >= base ? 'reveal' : undefined}>
              <div>{row(it, i)}</div>
            </div>
          ))}
          {pendingReply(state.items, state.phase) && (
            <div className="reply-pending" role="status" aria-label="Ka is replying">
              <ThinkingRing />
            </div>
          )}
        </div>
      </div>
      {empty && !busy && !dictating && (
        <div className="empty">
          {emptyState(onboarding) === 'setup' ? (
            <>
              <div className="lead" style={{ color: 'var(--t1)' }}>
                Ka doesn't know you yet.
              </div>
              <div className="sub" style={{ maxWidth: 420 }}>
                Add your basics, a resume and what other assistants know about you. Ka reads it once and you
                approve what it keeps.
              </div>
              <button className="primary" onClick={() => nav('/onboarding')}>
                Set up Ka
              </button>
            </>
          ) : (
            <div style={{ color: 'var(--t2)' }}>{HEADLINE}</div>
          )}
        </div>
      )}
      {/* the placeholder is the visible status; this line reads it out to screen readers */}
      <div className="vh" role="status">
        {busy || dictating ? placeholderFor(state.phase, !empty, lastTool, dictation.state, dictation.seconds) : ''}
      </div>
      <ModelPicker list={models} choice={choice} onChange={setChoice} disabled={busy} />
      <Composer
        disabled={busy}
        onSend={send}
        docked={state.phase !== 'searching' && (!empty || busy || dictating)}
        placeholder={placeholderFor(state.phase, !empty, lastTool, dictation.state, dictation.seconds)}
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
        strip={editing ? { label: 'Editing message', onCancel: cancelEdit } : undefined}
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

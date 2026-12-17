import { Icon } from '../../lib/icons'
import type { PendingAttachment } from './attachments'
import type { AttachmentRef } from './state'

/** Picked files above the composer: thumbnail or name, upload state, remove. */
export function PendingChips({ items, onRemove }: { items: PendingAttachment[]; onRemove: (key: string) => void }) {
  if (!items.length) return null
  return (
    <div className="att-chips" aria-label="Attached files">
      {items.map((x) => (
        <div key={x.key} className="att-chip" data-state={x.error ? 'error' : x.ref ? 'ready' : 'uploading'} title={x.error ?? x.name}>
          {x.previewUrl ? <img src={x.previewUrl} alt="" /> : <span className="att-name">{x.name}</span>}
          {x.error && <span className="att-error">{x.error}</span>}
          <button type="button" aria-label={`Remove ${x.name}`} onClick={() => onRemove(x.key)}>
            <Icon name="close" size={14} />
          </button>
        </div>
      ))}
    </div>
  )
}

/** Attachments in a sent message: images as thumbnails, documents by name. */
/** `canShow` false (flag attachments off): the content route is closed, so names only. */
export function SentAttachments({ items, canShow }: { items: AttachmentRef[]; canShow: boolean }) {
  return (
    <div className="att-sent">
      {items.map((a) =>
        !canShow ? (
          <span key={a.id} className="att-doc">
            {a.name}
          </span>
        ) : a.kind === 'image' ? (
          <a key={a.id} href={`/api/attachments/${a.id}/content`} target="_blank" rel="noreferrer">
            <img src={`/api/attachments/${a.id}/content`} alt={a.name} />
          </a>
        ) : (
          <a key={a.id} className="att-doc" href={`/api/attachments/${a.id}/content`} target="_blank" rel="noreferrer">
            {a.name}
          </a>
        ),
      )}
    </div>
  )
}

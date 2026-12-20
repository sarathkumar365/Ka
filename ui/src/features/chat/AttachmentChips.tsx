import { Icon, IconButton } from '../../core'
import type { PendingAttachment } from './attachments'
import type { AttachmentRef } from './state'
import { S } from '../../lib/strings'

/** Picked files above the composer (AttachmentChip): thumbnail or file icon, name, the error under it, upload state, remove. */
export function PendingChips({ items, onRemove }: { items: PendingAttachment[]; onRemove: (key: string) => void }) {
  if (!items.length) return null
  return (
    <div className="attchips" aria-label={S.attached}>
      {items.map((x) => (
        <div key={x.key} className="attchip" data-state={x.error ? 'error' : x.ref ? 'ready' : 'uploading'} title={x.error ?? x.name}>
          {x.previewUrl ? (
            <img src={x.previewUrl} alt="" />
          ) : (
            <span className="attchip-file">
              <Icon name="file" size={14} />
            </span>
          )}
          <span className="attchip-text">
            <span className="attchip-name">{x.name}</span>
            {x.error && <span className="attchip-error">{x.error}</span>}
          </span>
          <IconButton size="sm" icon="close" label={S.remove(x.name)} onClick={() => onRemove(x.key)} />
        </div>
      ))}
    </div>
  )
}

/** Attachments in a sent message: images as thumbnails, documents by name. */
export function SentAttachments({ items }: { items: AttachmentRef[] }) {
  return (
    <div className="att-sent">
      {items.map((a) =>
        a.kind === 'image' ? (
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

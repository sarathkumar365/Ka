import { useRef } from 'react'
import { Button, Row } from '../../core'
import { S } from '../../lib/strings'

const ACCEPT = '.pdf,.docx,.odt,.rtf,.html,.htm,.txt,.md'

export function StepDocuments({ files, onChange }: { files: File[]; onChange: (f: File[]) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const pick = (list: FileList | null) => list && onChange([...files, ...Array.from(list)].slice(0, 5))
  const T = S.onboarding
  const D = T.documents
  return (
    <div className="step">
      <h1>{D.title}</h1>
      <p className="lead">{D.lead}</p>
      <button
        type="button"
        className="obdrop"
        onClick={() => input.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault()
          pick(e.dataTransfer.files)
        }}
      >
        {T.drop}
      </button>
      <input
        ref={input}
        type="file"
        multiple
        accept={ACCEPT}
        hidden
        onChange={(e) => {
          pick(e.target.files)
          e.target.value = '' // so choosing the same file again still fires
        }}
      />
      {files.length === 0 ? (
        <div className="sub">{D.none}</div>
      ) : (
        <ul className="obrows">
          {files.map((f, i) => (
            <Row as="li" key={`${i}-${f.name}`}>
              <span className="c-grow obname">{f.name}</span>
              <Button kind="quiet" size="sm" aria-label={S.remove(f.name)} onClick={() => onChange(files.filter((_, j) => j !== i))}>
                {T.remove}
              </Button>
            </Row>
          ))}
        </ul>
      )}
      <div className="sub">{D.note}</div>
    </div>
  )
}

import { isValidElement, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { GENERIC } from '../../lib/api'
import { Icon } from '../../lib/icons'
import { S } from '../../lib/strings'
import { useCopy } from './useCopy'

/** The text of a `<pre><code>` block, without the trailing newline Markdown keeps. */
function codeText(node: ReactNode): string {
  if (typeof node === 'string') return node
  if (Array.isArray(node)) return node.map(codeText).join('')
  if (isValidElement<{ children?: ReactNode }>(node)) return codeText(node.props.children)
  return ''
}

function CodeBlock({ children }: { children?: ReactNode }) {
  const { state, copy } = useCopy()
  return (
    <div className="codewrap">
      <pre>{children}</pre>
      <button
        type="button"
        className="code-copy"
        aria-label={state === 'copied' ? S.copy.copied : S.copy.code}
        onClick={() => copy(codeText(children).replace(/\n$/, ''))}
      >
        <Icon name={state === 'copied' ? 'check' : 'copy'} size={14} />
      </button>
      {state === 'failed' && <span role="alert">{GENERIC}</span>}
    </div>
  )
}

// Raw HTML is never enabled (no rehype-raw) and react-markdown's default URL transform drops
// javascript: links, so model or tool output stays inert text.
export function Markdown({ text }: { text: string }) {
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        disallowedElements={['img']} // an image URL would send data to whoever hosts it
        unwrapDisallowed
        components={{
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer noopener">
              {children}
            </a>
          ),
          pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
          table: ({ children }) => (
            <div className="tablewrap">
              <table>{children}</table>
            </div>
          ),
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  )
}

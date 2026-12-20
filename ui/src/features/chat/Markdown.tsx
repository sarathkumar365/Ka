import { isValidElement, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { GENERIC } from '../../lib/api'
import { IconButton } from '../../core'
import { S } from '../../lib/strings'
import { useCopy } from './useCopy'

/** The text of a `<pre><code>` block, without the trailing newline Markdown keeps. */
function codeText(node: ReactNode): string {
  if (typeof node === 'string') return node
  if (Array.isArray(node)) return node.map(codeText).join('')
  if (isValidElement<{ children?: ReactNode }>(node)) return codeText(node.props.children)
  return ''
}

/** The language a fenced block names (`language-python` on its `<code>`), else "code". */
function codeLanguage(node: ReactNode): string {
  const child = Array.isArray(node) ? node[0] : node
  if (!isValidElement<{ className?: string }>(child)) return S.code
  return /language-([\w+#.-]+)/.exec(child.props.className ?? '')?.[1] ?? S.code
}

function CodeBlock({ children }: { children?: ReactNode }) {
  const { state, copy } = useCopy()
  return (
    <div className="codeblock">
      <div className="codeblock-bar">
        <span>{codeLanguage(children)}</span>
        <IconButton
          size="sm"
          icon={state === 'copied' ? 'check' : 'copy'}
          label={state === 'copied' ? S.copy.copied : S.copy.code}
          onClick={() => copy(codeText(children).replace(/\n$/, ''))}
        />
      </div>
      <pre>{children}</pre>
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

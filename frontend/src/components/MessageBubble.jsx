import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { BookOpen, ChevronDown, ChevronUp, Zap, Target, Tag } from 'lucide-react'
import { useState } from 'react'
import { useTheme } from '../context/ThemeContext'

// Keyed by workflow step number, so the wait says what is happening.
const STREAM_STATUS = {
  1: 'Analysing your question...',
  2: 'Searching your documents...',
  3: 'Writing the answer...',
  4: 'Gathering sources...',
}

const INTENT_COLOR = {
  question: '#3b82f6',
  summary_request: '#8b5cf6',
  comparison: '#f59e0b',
  definition: '#10b981',
  other: '#6b7280',
}

function ConfidenceBar({ value }) {
  const { theme } = useTheme()
  const pct = Math.round((value || 0) * 100)
  const color = pct > 70 ? '#10b981' : pct > 40 ? '#f59e0b' : '#ef4444'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 6 }}>
      <Target size={15} style={{ color, flexShrink: 0 }} />
      <div style={{ flex: 1, height: 6, background: theme.border, borderRadius: 4, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: 4, transition: 'width 0.5s' }} />
      </div>
      <span style={{ color, fontSize: 14, fontWeight: 700, minWidth: 42, flexShrink: 0 }}>{pct}%</span>
    </div>
  )
}

function Sources({ sources, isMobile }) {
  const { theme } = useTheme()
  const [open, setOpen] = useState(false)
  if (!sources || sources.length === 0) return null
  return (
    <div style={{ marginTop: 16, borderTop: `1px solid ${theme.border}`, paddingTop: 12 }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          background: 'none', border: 'none', color: theme.textMuted, cursor: 'pointer',
          display: 'flex', alignItems: 'center', gap: 8, fontSize: 14,
          padding: isMobile ? '4px 0' : 0,
        }}
      >
        <BookOpen size={15} />
        {sources.length} source{sources.length > 1 ? 's' : ''}
        {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
      </button>
      {open && (
        <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
          {sources.map((s, i) => (
            <div key={i} style={{
              background: theme.bgSurface3, borderRadius: 8, padding: '12px 14px',
              border: `1px solid ${theme.border}`,
            }}>
              <div style={{
                display: 'flex', justifyContent: 'space-between', marginBottom: 6,
                gap: 8, flexWrap: 'wrap',
              }}>
                <span style={{
                  color: theme.primaryLight, fontSize: 14, fontWeight: 600,
                  overflowWrap: 'anywhere',
                }}>
                  [{i + 1}] {s.document_title}
                </span>
                <span style={{ color: theme.textFaint, fontSize: 13, whiteSpace: 'nowrap' }}>
                  chunk {s.chunk_index} · {Math.round(s.relevance_score * 100)}% match
                </span>
              </div>
              <p style={{
                color: theme.textMuted, fontSize: 14, lineHeight: 1.6, margin: 0,
                overflowWrap: 'anywhere',
              }}>{s.excerpt}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function WorkflowSteps({ steps, isMobile }) {
  const { theme } = useTheme()
  const [open, setOpen] = useState(false)
  if (!steps || steps.length === 0) return null
  return (
    <div style={{ marginTop: 10 }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          background: 'none', border: 'none', color: theme.textFaintest, cursor: 'pointer',
          display: 'flex', alignItems: 'center', gap: 6, fontSize: 13,
          padding: isMobile ? '4px 0' : 0,
        }}
      >
        <Zap size={13} /> Workflow steps {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>
      {open && (
        <div style={{ marginTop: 8, paddingLeft: 14, borderLeft: `2px solid ${theme.border}` }}>
          {steps.map((s, i) => (
            <div key={i} style={{ color: theme.textFaint, fontSize: 13, marginBottom: 5 }}>
              <span style={{ color: theme.primaryLight, fontWeight: 600 }}>Step {s.step}:</span> {s.name}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MessageBubble({ message, isMobile }) {
  const { theme } = useTheme()
  const isUser = message.role === 'user'
  const bodySize = isMobile ? 16 : 17

  if (isUser) {
    return (
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: isMobile ? 18 : 24 }}>
        <div style={{
          maxWidth: isMobile ? '88%' : '72%', background: theme.userBubble, color: '#fff',
          borderRadius: '20px 20px 5px 20px',
          padding: isMobile ? '12px 16px' : '14px 20px',
          fontSize: bodySize, lineHeight: 1.65, overflowWrap: 'anywhere',
        }}>
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', gap: isMobile ? 10 : 14, marginBottom: isMobile ? 22 : 28 }}>
      <div style={{
        width: isMobile ? 32 : 38, height: isMobile ? 32 : 38, borderRadius: '50%', background: theme.primary,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        flexShrink: 0, fontSize: isMobile ? 14 : 16, fontWeight: 700, color: '#fff',
      }}>
        A
      </div>

      <div style={{ flex: 1, minWidth: 0 }}>
        {(message.intent || message.confidence !== null) && !message.streaming && (
          <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginBottom: 10, flexWrap: 'wrap' }}>
            {message.intent && (
              <span style={{
                fontSize: 13, padding: '3px 12px', borderRadius: 12,
                background: `${INTENT_COLOR[message.intent] || '#888'}22`,
                color: INTENT_COLOR[message.intent] || '#888',
                border: `1px solid ${INTENT_COLOR[message.intent] || '#888'}44`,
                fontWeight: 600, display: 'flex', alignItems: 'center', gap: 5,
              }}>
                <Tag size={12} /> {message.intent.replace('_', ' ')}
              </span>
            )}
            {message.confidence !== null && (
              <div style={{ flex: 1, minWidth: 140, maxWidth: isMobile ? 'none' : 240 }}>
                <ConfidenceBar value={message.confidence} />
              </div>
            )}
          </div>
        )}

        <div style={{
          color: theme.textSecondary, fontSize: bodySize, lineHeight: 1.75,
          overflowWrap: 'anywhere',
        }}>
          {message.streaming && message.content === '' ? (
            // The model can take double-digit seconds before its first token.
            // The workflow steps have already arrived by then, so name the
            // current one rather than showing an unchanging "Thinking...".
            <span style={{ color: theme.textFaintest, animation: 'pulse 1s infinite' }}>
              {STREAM_STATUS[message.steps?.[message.steps.length - 1]?.step] || 'Thinking...'}
            </span>
          ) : (
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                // react-markdown v9 dropped the `inline` prop, so block vs
                // inline has to be derived: a fenced block spans its opening
                // and closing fence lines, and carries a language- class when
                // one is given.
                code: ({ node, className, children }) => {
                  const isBlock = /language-/.test(className || '') ||
                    (node?.position && node.position.start.line !== node.position.end.line)
                  return isBlock
                    ? <pre style={{ background: theme.bgDeep, border: `1px solid ${theme.border}`, borderRadius: 10, padding: isMobile ? 12 : 18, overflowX: 'auto', margin: '14px 0', maxWidth: '100%' }}><code style={{ color: theme.textSecondary, fontSize: isMobile ? 13 : 14, whiteSpace: 'pre' }}>{children}</code></pre>
                    : <code style={{ background: theme.border, borderRadius: 5, padding: '2px 8px', fontSize: isMobile ? 14 : 15, color: theme.primaryLight, overflowWrap: 'anywhere' }}>{children}</code>
                },
                // `code` renders its own <pre> above, so drop the default wrapper.
                pre: ({ children }) => <>{children}</>,
                p: ({ children }) => <p style={{ margin: '0 0 14px' }}>{children}</p>,
                ul: ({ children }) => <ul style={{ paddingLeft: isMobile ? 20 : 22, margin: '0 0 14px' }}>{children}</ul>,
                ol: ({ children }) => <ol style={{ paddingLeft: isMobile ? 20 : 22, margin: '0 0 14px' }}>{children}</ol>,
                li: ({ children }) => <li style={{ marginBottom: 6 }}>{children}</li>,
                h1: ({ children }) => <h1 style={{ color: theme.text, fontSize: isMobile ? 20 : 22, fontWeight: 700, margin: '18px 0 10px' }}>{children}</h1>,
                h2: ({ children }) => <h2 style={{ color: theme.text, fontSize: isMobile ? 18 : 19, fontWeight: 600, margin: '16px 0 8px' }}>{children}</h2>,
                h3: ({ children }) => <h3 style={{ color: theme.textSecondary, fontSize: isMobile ? 16 : 17, fontWeight: 600, margin: '14px 0 6px' }}>{children}</h3>,
                strong: ({ children }) => <strong style={{ color: theme.text, fontWeight: 700 }}>{children}</strong>,
                blockquote: ({ children }) => <blockquote style={{ borderLeft: `3px solid ${theme.primary}`, paddingLeft: 14, color: theme.textMuted, margin: '14px 0' }}>{children}</blockquote>,
                // GFM tables have no natural narrow layout — scroll them
                // inside their own box rather than stretching the page.
                table: ({ children }) => (
                  <div style={{ overflowX: 'auto', margin: '14px 0', maxWidth: '100%' }}>
                    <table style={{ borderCollapse: 'collapse', fontSize: isMobile ? 14 : 15 }}>{children}</table>
                  </div>
                ),
                th: ({ children }) => <th style={{ border: `1px solid ${theme.border}`, padding: '8px 12px', textAlign: 'left', color: theme.text, whiteSpace: 'nowrap' }}>{children}</th>,
                td: ({ children }) => <td style={{ border: `1px solid ${theme.border}`, padding: '8px 12px' }}>{children}</td>,
              }}
            >
              {message.content}
            </ReactMarkdown>
          )}
          {message.streaming && message.content !== '' && (
            <span style={{
              display: 'inline-block', width: 10, height: 18, background: theme.primary,
              marginLeft: 3, verticalAlign: 'text-bottom', animation: 'blink 0.8s infinite',
            }} />
          )}
        </div>

        {!message.streaming && (
          <>
            <WorkflowSteps steps={message.steps} isMobile={isMobile} />
            <Sources sources={message.sources} isMobile={isMobile} />
          </>
        )}
      </div>
    </div>
  )
}

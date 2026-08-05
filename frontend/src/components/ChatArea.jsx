import { useRef, useEffect, useState } from 'react'
import { Send, FileSearch, Sparkles, Globe, Menu, Paperclip, Upload } from 'lucide-react'
import MessageBubble from './MessageBubble'
import { useTheme } from '../context/ThemeContext'

const SUGGESTIONS = [
  'Summarize the main points of this document',
  'What are the key findings mentioned?',
  'Compare the different sections',
  'What conclusions does this document draw?',
]

export default function ChatArea({
  messages, streaming, onSend, selectedDoc, documents,
  isMobile, onOpenSidebar, onUpload, uploading,
}) {
  const { theme } = useTheme()
  const [input, setInput] = useState('')
  const bottomRef = useRef()
  const textareaRef = useRef()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = () => {
    const q = input.trim()
    if (!q || streaming) return
    setInput('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
    onSend(q)
  }

  const handleKey = (e) => {
    // On phones Enter is the newline key — sending on it makes multi-line
    // queries impossible, so there the send button is the only way.
    if (isMobile) return
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const selectedDocName = documents.find(d => d.id === selectedDoc)?.title
  const isEmpty = messages.length === 0
  const isEmptyLibrary = documents.length === 0
  const canSend = input.trim() && !streaming && documents.length > 0

  const maxTextareaHeight = isMobile ? 120 : 180

  return (
    <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', background: theme.bg, overflow: 'hidden' }}>

      {/* Header */}
      <div style={{
        padding: isMobile ? '12px 14px' : '18px 32px',
        borderBottom: `1px solid ${theme.border}`,
        display: 'flex', alignItems: 'center', gap: isMobile ? 10 : 14,
        flexShrink: 0,
      }}>
        {isMobile ? (
          <button
            onClick={onOpenSidebar}
            aria-label="Open menu"
            style={{
              background: 'none', border: 'none', cursor: 'pointer', color: theme.text,
              padding: 6, margin: -6, display: 'flex', alignItems: 'center', flexShrink: 0,
            }}
          >
            <Menu size={24} />
          </button>
        ) : (
          <Sparkles size={22} style={{ color: theme.primary, flexShrink: 0 }} />
        )}

        <span style={{
          color: theme.text, fontWeight: 700, fontSize: isMobile ? 16 : 18,
          flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
        }}>
          {selectedDocName ? `Querying: ${selectedDocName}` : 'All Documents'}
        </span>

        {selectedDoc ? (
          <span style={{
            fontSize: 13, padding: '4px 12px', background: theme.primaryDim,
            color: theme.primaryLight, borderRadius: 12, border: `1px solid ${theme.primaryBorder}`,
            display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0, whiteSpace: 'nowrap',
          }}>
            <FileSearch size={13} /> {isMobile ? 'Focused' : 'Focused on document'}
          </span>
        ) : (
          <span style={{
            fontSize: isMobile ? 13 : 14, color: theme.textFaintest,
            display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0, whiteSpace: 'nowrap',
          }}>
            <Globe size={14} />
            {isMobile
              ? `${documents.length} doc${documents.length !== 1 ? 's' : ''}`
              : `Searching ${documents.length} document${documents.length !== 1 ? 's' : ''}`}
          </span>
        )}
      </div>

      {/* Messages */}
      <div style={{
        flex: 1, overflowY: 'auto',
        padding: isMobile ? '18px 14px' : '32px 40px',
        maxWidth: 900, width: '100%', margin: '0 auto',
        WebkitOverflowScrolling: 'touch',
      }}>
        {isEmpty ? (
          <div style={{
            display: 'flex', flexDirection: 'column', alignItems: 'center',
            paddingTop: isMobile ? 32 : 80, gap: isMobile ? 24 : 32,
          }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{
                width: isMobile ? 64 : 80, height: isMobile ? 64 : 80, borderRadius: '50%',
                background: `linear-gradient(135deg, ${theme.primary}, ${theme.primaryLight})`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                margin: '0 auto 20px', fontSize: isMobile ? 30 : 36,
              }}>
                🧠
              </div>
              <h2 style={{ color: theme.text, fontSize: isMobile ? 24 : 28, fontWeight: 700, marginBottom: 12 }}>
                DOCent
              </h2>
              <p style={{
                color: theme.textFaint, fontSize: isMobile ? 15 : 17, maxWidth: 440,
                lineHeight: 1.7, margin: '0 auto',
              }}>
                {documents.length === 0
                  ? 'Upload a document to get started.'
                  : "Ask any question about your documents. I'll find relevant context and answer accurately."}
              </p>

              {/* Always offer a labelled way to upload. With documents
                  present the paperclip alone is too easy to miss, which
                  leaves "New Chat" looking like a dead end. */}
              <button
                onClick={onUpload}
                disabled={uploading}
                style={{
                  marginTop: 24, padding: isMobile ? '13px 22px' : '14px 26px',
                  borderRadius: 10,
                  cursor: uploading ? 'not-allowed' : 'pointer',
                  display: 'inline-flex', alignItems: 'center', gap: 10,
                  fontSize: isEmptyLibrary ? 16 : 15, fontWeight: 600,
                  opacity: uploading ? 0.7 : 1,
                  // Primary when there is nothing to ask about yet; quieter
                  // once documents exist and asking is the main action.
                  background: isEmptyLibrary ? theme.primary : 'transparent',
                  border: isEmptyLibrary ? 'none' : `1px solid ${theme.border2}`,
                  color: isEmptyLibrary ? '#fff' : theme.textMuted,
                }}
              >
                <Upload size={18} />
                {uploading
                  ? 'Uploading...'
                  : isEmptyLibrary ? 'Upload Document' : 'Upload another document'}
              </button>
            </div>

            {documents.length > 0 && (
              <div style={{
                display: 'grid',
                gridTemplateColumns: isMobile ? '1fr' : '1fr 1fr',
                gap: isMobile ? 10 : 14, maxWidth: 560, width: '100%',
              }}>
                {SUGGESTIONS.map((s, i) => (
                  <button
                    key={i}
                    onClick={() => { setInput(s); textareaRef.current?.focus() }}
                    style={{
                      background: theme.bgSurface2, border: `1px solid ${theme.border2}`, borderRadius: 12,
                      padding: isMobile ? '14px 16px' : '16px 18px', color: theme.textMuted, cursor: 'pointer',
                      fontSize: isMobile ? 14 : 15, textAlign: 'left', lineHeight: 1.5,
                      transition: 'all 0.15s',
                    }}
                    onMouseEnter={e => { e.currentTarget.style.borderColor = theme.primary; e.currentTarget.style.color = theme.text }}
                    onMouseLeave={e => { e.currentTarget.style.borderColor = theme.border2; e.currentTarget.style.color = theme.textMuted }}
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          messages.map(msg => <MessageBubble key={msg.id} message={msg} isMobile={isMobile} />)
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div style={{
        padding: isMobile
          ? '10px 12px calc(10px + env(safe-area-inset-bottom))'
          : '16px 40px 28px',
        maxWidth: 900, width: '100%', margin: '0 auto', flexShrink: 0,
      }}>
        <div style={{
          background: theme.bgSurface2, border: `1px solid ${theme.border3}`, borderRadius: 16,
          display: 'flex', alignItems: 'flex-end', gap: 10,
          padding: isMobile ? '10px 12px' : '14px 18px',
        }}>
          <button
            onClick={onUpload}
            disabled={uploading}
            aria-label="Upload document"
            title="Upload document"
            style={{
              width: 40, height: 40, borderRadius: 10, border: 'none', flexShrink: 0,
              background: 'transparent', color: uploading ? theme.textFaintest : theme.textMuted,
              cursor: uploading ? 'not-allowed' : 'pointer',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              transition: 'all 0.15s',
            }}
            onMouseEnter={e => { if (!uploading) { e.currentTarget.style.background = theme.border; e.currentTarget.style.color = theme.text } }}
            onMouseLeave={e => { e.currentTarget.style.background = 'transparent'; e.currentTarget.style.color = uploading ? theme.textFaintest : theme.textMuted }}
          >
            <Paperclip size={19} style={uploading ? { animation: 'pulse 1s infinite' } : undefined} />
          </button>
          <textarea
            ref={textareaRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
            placeholder={documents.length === 0
              ? (isMobile ? 'Upload a document first...' : 'Upload a document to start chatting...')
              : (isMobile ? 'Ask anything...' : 'Ask anything about your documents...')}
            disabled={streaming || documents.length === 0}
            rows={1}
            style={{
              flex: 1, minWidth: 0, background: 'transparent', border: 'none', outline: 'none',
              color: theme.text,
              // Must stay >= 16px: iOS Safari auto-zooms into smaller inputs on focus.
              fontSize: isMobile ? 16 : 17,
              resize: 'none', fontFamily: 'inherit',
              lineHeight: 1.6, maxHeight: maxTextareaHeight, overflowY: 'auto',
            }}
            onInput={e => {
              e.target.style.height = 'auto'
              e.target.style.height = Math.min(e.target.scrollHeight, maxTextareaHeight) + 'px'
            }}
          />
          <button
            onClick={handleSend}
            disabled={!canSend}
            aria-label="Send"
            style={{
              width: 44, height: 44, borderRadius: 10, border: 'none', flexShrink: 0,
              background: canSend ? theme.primary : theme.border,
              color: canSend ? '#fff' : theme.textFaintest,
              cursor: canSend ? 'pointer' : 'default',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              transition: 'all 0.15s',
            }}
          >
            <Send size={18} />
          </button>
        </div>
        <div style={{
          color: theme.textFaintest, fontSize: isMobile ? 12 : 13,
          marginTop: isMobile ? 7 : 10, textAlign: 'center',
        }}>
          {isMobile ? 'Powered by Gemini' : 'Enter to send · Shift+Enter for new line · Powered by Gemini'}
        </div>
      </div>
    </div>
  )
}

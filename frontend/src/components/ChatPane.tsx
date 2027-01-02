import { useEffect, useRef, useState, type DragEvent, type FormEvent, type RefObject } from 'react'
import type { ChatDocument, ChatMessage } from '../types'
import { Icon } from './Icons'
import { MarkdownContent } from './MarkdownContent'

type ChatPaneProps = {
  title: string
  documents: ChatDocument[]
  messages: ChatMessage[]
  draft: string
  answering: boolean
  streamStatus: string
  loadingMessages: boolean
  onDraftChange: (value: string) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  onQuickAsk: (question: string) => void
  onCancelAnswer: () => void
  onAddSource: () => void
  onDropPdf: (file: File | undefined) => void
  messageList: RefObject<HTMLDivElement | null>
}

const starterPrompts = [
  'Summarize the key points across these documents',
  'What policies, dates, or deadlines should I know?',
  'List any eligibility rules or exceptions mentioned',
]

export function ChatPane({
  title,
  documents,
  messages,
  draft,
  answering,
  streamStatus,
  loadingMessages,
  onDraftChange,
  onSubmit,
  onQuickAsk,
  onCancelAnswer,
  onAddSource,
  onDropPdf,
  messageList,
}: ChatPaneProps) {
  const [copiedId, setCopiedId] = useState('')
  const [dragging, setDragging] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [draft])

  function copyText(id: string, content: string) {
    void navigator.clipboard?.writeText(content)
    setCopiedId(id)
    window.setTimeout(() => {
      setCopiedId((current) => (current === id ? '' : current))
    }, 1800)
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    if (!dragging) setDragging(true)
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>) {
    if (event.currentTarget.contains(event.relatedTarget as Node | null)) return
    setDragging(false)
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setDragging(false)
    const file = event.dataTransfer.files?.[0]
    if (file) onDropPdf(file)
  }

  return (
    <section
      className={`chat-pane ${dragging ? 'is-dragging' : ''}`}
      aria-label="Chat"
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      {dragging && (
        <div className="drop-overlay" aria-live="polite">
          <div className="drop-overlay-card">
            <Icon name="upload" size={26} />
            <strong>Drop PDF to add a source</strong>
            <span>It will be indexed into this notebook</span>
          </div>
        </div>
      )}

      {answering && (
        <div className="stream-bar" role="status">
          <span className="spin-dot" aria-hidden="true" />
          <span className="stream-bar-text">{streamStatus || 'Searching your sources…'}</span>
          <button type="button" className="stop-btn" onClick={onCancelAnswer}>
            <Icon name="stop" size={12} />
            Stop
          </button>
        </div>
      )}

      <div className="chat-scroll" ref={messageList}>
        <div className="chat-container">
          {loadingMessages && (
            <p className="loading-note" role="status">Loading conversation…</p>
          )}

          {messages.length === 0 ? (
            <div className="chat-welcome">
              <div className="welcome-badge">
                <Icon name="spark" size={22} />
              </div>
              <h1>{title}</h1>
              <p>
                {documents.length > 0
                  ? `Ask anything about your ${documents.length} ${documents.length === 1 ? 'source' : 'sources'}. Every answer cites exact pages.`
                  : 'Upload a PDF from the sidebar or drop it right here to start asking grounded questions.'}
              </p>

              {documents.length > 0 ? (
                <div className="starter-grid">
                  {starterPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="starter-chip"
                      onClick={() => onQuickAsk(prompt)}
                      disabled={answering}
                    >
                      <span>{prompt}</span>
                      <Icon name="arrowUpRight" size={15} />
                    </button>
                  ))}
                </div>
              ) : (
                <button type="button" className="btn-primary" onClick={onAddSource}>
                  <Icon name="upload" size={16} />
                  Upload your first PDF
                </button>
              )}
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message) => (
                <article key={message.id} className={`msg-row ${message.role}`}>
                  {message.role === 'user' ? (
                    <div className="msg-user-bubble">
                      <p>{message.content}</p>
                    </div>
                  ) : (
                    <div className="msg-assistant">
                      <span className="assistant-mark" aria-hidden="true">
                        <Icon name="spark" size={15} />
                      </span>
                      <div className="msg-assistant-body">
                        {message.id === 'streaming-answer' && (
                          <div className="provisional-pill" role="status">
                            <span className="spin-dot tiny" aria-hidden="true" />
                            Generating · not yet validated
                          </div>
                        )}
                        <MarkdownContent
                          content={message.content}
                          citations={
                            message.id !== 'streaming-answer' ? message.citations : undefined
                          }
                          chunks={message.id !== 'streaming-answer' ? message.chunks : undefined}
                        />

                        {message.id !== 'streaming-answer' && message.citations?.length ? (
                          <div className="citations-row" aria-label="Sources cited">
                            {message.citations.map((citation, index) => (
                              <span
                                className="cite-pill"
                                key={`${citation.source}-${citation.page}-${index}`}
                                title={`${citation.source} — page ${citation.page}`}
                              >
                                <span className="cite-num">{index + 1}</span>
                                <span className="cite-file">{citation.source}</span>
                                <span className="cite-page">p. {citation.page}</span>
                              </span>
                            ))}
                          </div>
                        ) : null}

                        {message.id !== 'streaming-answer' && (
                          <div className="msg-actions">
                            <button
                              type="button"
                              className="action-btn"
                              onClick={() => copyText(message.id, message.content)}
                              aria-label="Copy answer"
                            >
                              <Icon name={copiedId === message.id ? 'check' : 'copy'} size={14} />
                              <span>{copiedId === message.id ? 'Copied' : 'Copy'}</span>
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}

          {answering && !messages.some((message) => message.id === 'streaming-answer') && (
            <div className="msg-row assistant">
              <div className="msg-assistant">
                <span className="assistant-mark pulse" aria-hidden="true">
                  <Icon name="spark" size={15} />
                </span>
                <div className="thinking-row">
                  <span className="typing-dots" aria-hidden="true">
                    <i />
                    <i />
                    <i />
                  </span>
                  <span>Searching your sources…</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="composer-shell">
        <form className="composer-box" onSubmit={onSubmit}>
          <textarea
            ref={textareaRef}
            aria-label="Ask a question about your sources"
            placeholder={
              documents.length > 0
                ? 'Ask a question about your documents…'
                : 'Upload a PDF to start asking questions…'
            }
            value={draft}
            onChange={(event) => onDraftChange(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
            rows={1}
          />
          <div className="composer-bar">
            <div className="composer-left">
              <button
                type="button"
                className="composer-attach-btn"
                onClick={onAddSource}
                aria-label="Upload PDF source"
                title="Upload PDF source"
              >
                <Icon name="plus" size={16} />
                <span>Add PDF</span>
              </button>
              <span className="composer-meta">
                {documents.length} {documents.length === 1 ? 'source' : 'sources'}
              </span>
            </div>
            <div className="composer-right">
              <span className="kbd-hint hide-sm">Enter to send</span>
              <button
                type="submit"
                className="send-btn"
                aria-label="Send question"
                disabled={!draft.trim() || answering}
              >
                <Icon name="send" size={17} />
              </button>
            </div>
          </div>
        </form>
        <p className="composer-footnote">
          Answers are grounded in uploaded PDFs. Double-check critical details against cited pages.
        </p>
      </div>
    </section>
  )
}

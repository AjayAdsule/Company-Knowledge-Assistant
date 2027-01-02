import { useEffect, useRef, useState, type DragEvent, type FormEvent, type RefObject } from 'react'
import type { ChatDocument, ChatMessage, SearchStrategies } from '../types'
import { Icon } from './Icons'
import { MarkdownContent } from './MarkdownContent'

type ChatPaneProps = {
  title: string
  documents: ChatDocument[]
  messages: ChatMessage[]
  draft: string
  answering: boolean
  streamStatus: string
  strategies: SearchStrategies
  onStrategiesChange: (next: SearchStrategies) => void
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

const strategyOptions: Array<{ key: keyof SearchStrategies; label: string; hint: string }> = [
  { key: 'include_rewrite', label: 'Rewrite', hint: 'Clarify phrasing with document hints' },
  { key: 'include_step_back', label: 'Step-back', hint: 'Add a broader background query' },
  { key: 'include_subquestions', label: 'Subquestions', hint: 'Split multi-part questions' },
  { key: 'include_hyde', label: 'HyDE', hint: 'Search with a hypothetical passage' },
]

export function ChatPane({
  title,
  documents,
  messages,
  draft,
  answering,
  streamStatus,
  strategies,
  onStrategiesChange,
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
  const [expandedSources, setExpandedSources] = useState<Record<string, boolean>>({})
  const [dragging, setDragging] = useState(false)
  const [strategyMenuOpen, setStrategyMenuOpen] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const strategyWrapRef = useRef<HTMLDivElement>(null)

  const enabledCount = strategyOptions.filter((option) => strategies[option.key]).length
  const allEnabled = enabledCount === strategyOptions.length

  function toggleStrategy(key: keyof SearchStrategies) {
    onStrategiesChange({ ...strategies, [key]: !strategies[key] })
  }

  function toggleAllStrategies() {
    const nextValue = !allEnabled
    onStrategiesChange({
      include_rewrite: nextValue,
      include_step_back: nextValue,
      include_subquestions: nextValue,
      include_hyde: nextValue,
    })
  }

  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [draft])

  useEffect(() => {
    if (!strategyMenuOpen) return
    function handleClickOutside(event: MouseEvent) {
      if (strategyWrapRef.current && !strategyWrapRef.current.contains(event.target as Node)) {
        setStrategyMenuOpen(false)
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') setStrategyMenuOpen(false)
    }
    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleEscape)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleEscape)
    }
  }, [strategyMenuOpen])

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
            <Icon name="stop" size={11} />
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
              <h1>{documents.length > 0 ? title : 'Add a PDF to get started'}</h1>
              <p>
                {documents.length > 0
                  ? `Ask anything across your ${documents.length} ${documents.length === 1 ? 'source' : 'sources'}. Every answer cites exact pages.`
                  : 'Upload a PDF using the + button below or drop it anywhere on this screen.'}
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
                            aria-label={copiedId === message.id ? 'Answer copied' : 'Copy answer'}
                          >
                            <Icon name={copiedId === message.id ? 'check' : 'copy'} size={14} />
                            <span>{copiedId === message.id ? 'Copied' : 'Copy'}</span>
                          </button>
                          {message.chunks?.length ? (
                            <button
                              type="button"
                              className="action-btn"
                              onClick={() =>
                                setExpandedSources((current) => ({
                                  ...current,
                                  [message.id]: !current[message.id],
                                }))
                              }
                              aria-expanded={Boolean(expandedSources[message.id])}
                              aria-controls={`retrieval-panel-${message.id}`}
                            >
                              <Icon name="fileText" size={14} />
                              <span>
                                {expandedSources[message.id]
                                  ? 'Hide retrieval'
                                  : `Retrieval (${message.chunks.length})`}
                              </span>
                            </button>
                          ) : null}
                        </div>
                      )}

                      {message.id !== 'streaming-answer' &&
                      message.chunks?.length &&
                      expandedSources[message.id] ? (
                        <div
                          id={`retrieval-panel-${message.id}`}
                          className="retrieval-debug-panel"
                          role="region"
                          aria-label="Matched retrieval chunks"
                        >
                          {message.chunks.map((chunk) => (
                            <div key={chunk.chunk_id} className="retrieval-debug-item">
                              <div className="retrieval-debug-meta">
                                <strong>{chunk.source}</strong>
                                <span>p. {chunk.page}</span>
                                <span>RRF {chunk.rrf_score.toFixed(4)}</span>
                              </div>
                              <div className="retrieval-strategy-tags">
                                {chunk.matched_strategies.map((strategy) => (
                                  <span key={strategy} className="strategy-tag">
                                    {strategy}
                                  </span>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}

          {answering && !messages.some((message) => message.id === 'streaming-answer') && (
            <div className="msg-row assistant">
              <div className="thinking-row">
                <span className="typing-dots" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
                <span>Searching your sources…</span>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="composer-shell">
        <form className="composer-pill" onSubmit={onSubmit}>
          <button
            type="button"
            className="composer-attach-circle"
            onClick={onAddSource}
            aria-label="Upload PDF source"
            title="Upload PDF source"
          >
            <Icon name="plus" size={19} />
          </button>

          <textarea
            ref={textareaRef}
            aria-label="Ask a question about your sources"
            placeholder={
              documents.length > 0
                ? 'Ask anything about your documents…'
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

          <div className="composer-right-controls">
            <div className="strategy-popover-wrap" ref={strategyWrapRef}>
              <button
                type="button"
                className={`strategy-trigger-pill ${strategyMenuOpen ? 'open' : ''}`}
                aria-expanded={strategyMenuOpen}
                aria-controls="strategy-popover-menu"
                aria-label={`Search strategies (${enabledCount} active)`}
                disabled={answering}
                onClick={() => setStrategyMenuOpen((open) => !open)}
                title="Configure search strategies"
              >
                <Icon name="sliders" size={15} />
                <span className="hide-sm">Search</span>
                {enabledCount > 0 && <span className="strategy-count">{enabledCount}</span>}
              </button>

              {strategyMenuOpen && (
                <div
                  id="strategy-popover-menu"
                  className="strategy-popover"
                  role="group"
                  aria-label="Search strategies"
                >
                  <div className="strategy-popover-head">
                    <span>Search strategies</span>
                    <button
                      type="button"
                      className="text-link"
                      aria-pressed={allEnabled}
                      onClick={toggleAllStrategies}
                    >
                      {allEnabled ? 'Clear all' : 'Enable all'}
                    </button>
                  </div>
                  {strategyOptions.map((option) => {
                    const active = strategies[option.key]
                    return (
                      <button
                        key={option.key}
                        type="button"
                        className={`strategy-option-row ${active ? 'active' : ''}`}
                        aria-pressed={active}
                        disabled={answering}
                        onClick={() => toggleStrategy(option.key)}
                      >
                        <span className="strategy-option-copy">
                          <strong>{option.label}</strong>
                          <span>{option.hint}</span>
                        </span>
                        {active && <Icon name="check" size={15} />}
                      </button>
                    )
                  })}
                </div>
              )}
            </div>

            {answering ? (
              <button
                type="button"
                className="send-btn"
                onClick={onCancelAnswer}
                aria-label="Stop generating"
                title="Stop generating"
              >
                <Icon name="stop" size={14} />
              </button>
            ) : (
              <button
                type="submit"
                className="send-btn"
                aria-label="Send question"
                title="Send"
                disabled={!draft.trim()}
              >
                <Icon name="send" size={17} />
              </button>
            )}
          </div>
        </form>
        <p className="composer-footnote">
          Answers are grounded in uploaded PDFs. Double-check important details against cited pages.
        </p>
      </div>
    </section>
  )
}

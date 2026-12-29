import { useState, type FormEvent } from 'react'
import type { Chat, User } from '../types'
import { BrandMark, Icon } from './Icons'

type HomeViewProps = {
  user: User
  chats: Chat[]
  search: string
  theme: 'light' | 'dark'
  notice: string
  creating: boolean
  onSearchChange: (value: string) => void
  onCreateNotebook: () => void
  onOpenNotebook: (chat: Chat) => void
  onRenameNotebook: (chat: Chat, title: string) => void
  onDeleteNotebook: (chat: Chat) => void
  onToggleTheme: () => void
  onLogout: () => void
  onDismissNotice: () => void
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date(value))
}

function initials(email: string): string {
  return (
    email
      .split('@')[0]
      .split(/[._-]/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join('') || 'U'
  )
}

export function HomeView({
  user,
  chats,
  search,
  theme,
  notice,
  creating,
  onSearchChange,
  onCreateNotebook,
  onOpenNotebook,
  onRenameNotebook,
  onDeleteNotebook,
  onToggleTheme,
  onLogout,
  onDismissNotice,
}: HomeViewProps) {
  const [editingId, setEditingId] = useState('')
  const [editingTitle, setEditingTitle] = useState('')
  const firstName = user.email.split('@')[0].split(/[._-]/)[0] || 'there'
  const displayName = firstName.charAt(0).toUpperCase() + firstName.slice(1)

  function submitCardRename(event: FormEvent<HTMLFormElement>, chat: Chat) {
    event.preventDefault()
    event.stopPropagation()
    const next = editingTitle.trim()
    if (next && next !== chat.title) {
      onRenameNotebook(chat, next)
    }
    setEditingId('')
  }

  return (
    <div className="home-shell">
      <header className="home-topbar">
        <div className="brand-lockup">
          <BrandMark />
          <span>People Notebook</span>
        </div>
        <div className="home-topbar-actions">
          <button
            type="button"
            className="icon-btn"
            onClick={onToggleTheme}
            aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
          >
            <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={17} />
          </button>
          <div className="user-pill" title={user.email}>
            <span className="avatar-chip">{initials(user.email)}</span>
            <span className="user-pill-email">{user.email}</span>
          </div>
          <button type="button" className="ghost-btn" onClick={onLogout}>
            <Icon name="logout" size={16} />
            <span className="hide-sm">Sign out</span>
          </button>
        </div>
      </header>

      <main className="home-main">
        <section className="home-hero">
          <div>
            <p className="eyebrow">Employee Knowledge Workspace</p>
            <h1>Welcome back, {displayName}</h1>
            <p className="home-subtitle">
              Organize PDFs into focused notebooks and get fast answers backed by page citations.
            </p>
          </div>
          <button
            type="button"
            className="btn-primary"
            onClick={onCreateNotebook}
            disabled={creating}
          >
            <Icon name="plus" size={17} />
            {creating ? 'Creating…' : 'New notebook'}
          </button>
        </section>

        <section className="home-toolbar" aria-label="Filter notebooks">
          <div className="search-field">
            <Icon name="search" size={16} />
            <input
              type="search"
              aria-label="Search notebooks"
              placeholder="Search notebooks by title…"
              value={search}
              onChange={(event) => onSearchChange(event.target.value)}
            />
          </div>
          <span className="count-label">
            {chats.length} {chats.length === 1 ? 'notebook' : 'notebooks'}
          </span>
        </section>

        {notice && (
          <div className="inline-alert" role="status">
            <Icon name="alert" size={16} />
            <span>{notice}</span>
            <button type="button" onClick={onDismissNotice} aria-label="Dismiss message">
              <Icon name="x" size={15} />
            </button>
          </div>
        )}

        {chats.length > 0 ? (
          <div className="notebook-grid">
            {chats.map((chat) => {
              const isEditing = editingId === chat.chat_id
              return (
                <div
                  className="nb-card"
                  key={chat.chat_id}
                  role="button"
                  tabIndex={0}
                  onClick={() => {
                    if (!isEditing) onOpenNotebook(chat)
                  }}
                  onKeyDown={(event) => {
                    if (!isEditing && (event.key === 'Enter' || event.key === ' ')) {
                      event.preventDefault()
                      onOpenNotebook(chat)
                    }
                  }}
                >
                  <div className="nb-card-top">
                    <span className="nb-card-icon">
                      <Icon name="book" size={18} />
                    </span>
                    <div
                      className="nb-card-actions"
                      onClick={(event) => event.stopPropagation()}
                      onKeyDown={(event) => event.stopPropagation()}
                    >
                      <button
                        type="button"
                        className="icon-btn subtle"
                        onClick={() => {
                          setEditingId(chat.chat_id)
                          setEditingTitle(chat.title)
                        }}
                        aria-label={`Rename ${chat.title}`}
                        title="Rename notebook"
                      >
                        <Icon name="edit" size={14} />
                      </button>
                      <button
                        type="button"
                        className="icon-btn subtle danger"
                        onClick={() => onDeleteNotebook(chat)}
                        aria-label={`Delete ${chat.title}`}
                        title="Delete notebook"
                      >
                        <Icon name="trash" size={14} />
                      </button>
                    </div>
                  </div>
                  <div className="nb-card-body">
                    {isEditing ? (
                      <form
                        className="nb-card-rename"
                        onSubmit={(event) => submitCardRename(event, chat)}
                        onClick={(event) => event.stopPropagation()}
                      >
                        <input
                          aria-label="Notebook title"
                          value={editingTitle}
                          maxLength={200}
                          onChange={(event) => setEditingTitle(event.target.value)}
                          onKeyDown={(event) => {
                            if (event.key === 'Escape') setEditingId('')
                          }}
                          autoFocus
                        />
                        <button type="submit" className="icon-btn subtle" aria-label="Save title">
                          <Icon name="check" size={15} />
                        </button>
                      </form>
                    ) : (
                      <h3>{chat.title}</h3>
                    )}
                    <p>Created {formatDate(chat.created_at)}</p>
                  </div>
                </div>
              )
            })}
          </div>
        ) : (
          <div className="empty-panel">
            <span className="empty-badge">
              <Icon name={search ? 'search' : 'folder'} size={22} />
            </span>
            <h2>{search ? 'No matching notebooks' : 'Create your first notebook'}</h2>
            <p>
              {search
                ? 'Try a different search term or clear the filter.'
                : 'Group policies, guides, or project PDFs together and ask cited questions.'}
            </p>
            {!search && (
              <button
                type="button"
                className="btn-secondary"
                onClick={onCreateNotebook}
                disabled={creating}
              >
                <Icon name="plus" size={16} />
                New notebook
              </button>
            )}
          </div>
        )}
      </main>
    </div>
  )
}

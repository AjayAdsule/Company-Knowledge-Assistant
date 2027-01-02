import { useState, type FormEvent } from 'react'
import type { Chat, ChatDocument, User } from '../types'
import { BrandMark, Icon } from './Icons'

type SidebarProps = {
  user: User
  chats: Chat[]
  activeChatId: string
  documents: ChatDocument[]
  uploading: string
  uploadStatus: string
  theme: 'light' | 'dark'
  mobileOpen: boolean
  collapsed: boolean
  onCloseMobile: () => void
  onToggleCollapse: () => void
  onHome: () => void
  onCreateNotebook: () => void
  onOpenNotebook: (chat: Chat) => void
  onRenameNotebook: (chat: Chat, title: string) => void
  onDeleteNotebook: (chat: Chat) => void
  onUploadClick: () => void
  onToggleTheme: () => void
  onLogout: () => void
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

export function Sidebar({
  user,
  chats,
  activeChatId,
  documents,
  uploading,
  uploadStatus,
  theme,
  mobileOpen,
  collapsed,
  onCloseMobile,
  onToggleCollapse,
  onHome,
  onCreateNotebook,
  onOpenNotebook,
  onRenameNotebook,
  onDeleteNotebook,
  onUploadClick,
  onToggleTheme,
  onLogout,
}: SidebarProps) {
  const [editingId, setEditingId] = useState('')
  const [editingTitle, setEditingTitle] = useState('')

  function startRename(chat: Chat) {
    setEditingId(chat.chat_id)
    setEditingTitle(chat.title)
  }

  function submitSidebarRename(event: FormEvent<HTMLFormElement>, chat: Chat) {
    event.preventDefault()
    const next = editingTitle.trim()
    if (next && next !== chat.title) {
      onRenameNotebook(chat, next)
    }
    setEditingId('')
  }

  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`workspace-sidebar ${mobileOpen ? 'mobile-open' : ''} ${collapsed ? 'is-collapsed' : ''}`}
        aria-label="Workspace navigation and sources"
      >
        <div className="sidebar-head">
          <button
            type="button"
            className="brand-lockup compact"
            onClick={onHome}
            aria-label="All notebooks"
          >
            <BrandMark />
            {!collapsed && <span>People Notebook</span>}
          </button>
          <button
            type="button"
            className="icon-btn desktop-only"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <Icon name="sidebar" size={17} />
          </button>
          <button
            type="button"
            className="icon-btn mobile-only"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
          >
            <Icon name="x" size={18} />
          </button>
        </div>

        {!collapsed ? (
          <div className="sidebar-scroll">
            <nav className="sidebar-nav" aria-label="Primary actions">
              <button
                type="button"
                className="sidebar-nav-item"
                onClick={onCreateNotebook}
              >
                <Icon name="plus" size={16} />
                <span>New notebook</span>
              </button>
              <button
                type="button"
                className="sidebar-nav-item"
                onClick={onUploadClick}
                disabled={Boolean(uploading)}
              >
                <Icon name="upload" size={16} />
                <span>{uploading ? 'Uploading…' : 'Upload PDF'}</span>
              </button>
              <button
                type="button"
                className="sidebar-nav-item"
                onClick={onHome}
              >
                <Icon name="folder" size={16} />
                <span>All notebooks</span>
              </button>
            </nav>

            <section className="sidebar-section" aria-label="Sources in this notebook">
              <div className="sidebar-section-header">
                <span>Sources</span>
                <span className="pill-count">{documents.length}</span>
              </div>

              {uploadStatus && (
                <div className="upload-banner" role="status">
                  <span className={uploading ? 'spin-dot' : 'ready-dot'} aria-hidden="true" />
                  <span>{uploadStatus}</span>
                </div>
              )}

              {documents.length > 0 ? (
                <ul className="source-list">
                  {documents.map((doc, idx) => (
                    <li key={doc.document_id} className="source-item" title={doc.filename}>
                      <span className="source-file-badge">PDF</span>
                      <span className="source-name">{doc.filename}</span>
                      <span className="source-idx">{idx + 1}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="sidebar-empty">
                  No PDFs yet. Use Upload PDF or drop a file in chat.
                </p>
              )}
            </section>

            <section className="sidebar-section" aria-label="Your notebooks">
              <div className="sidebar-section-header">
                <span>Notebooks</span>
                <button type="button" className="text-link" onClick={onHome}>
                  View all
                </button>
              </div>
              <ul className="nb-switcher">
                {chats.map((chat) => {
                  const active = chat.chat_id === activeChatId
                  const isEditing = editingId === chat.chat_id
                  return (
                    <li key={chat.chat_id} className={`nb-switch-row ${active ? 'active' : ''}`}>
                      {isEditing ? (
                        <form
                          className="nb-switch-rename"
                          onSubmit={(event) => submitSidebarRename(event, chat)}
                        >
                          <input
                            aria-label={`Rename ${chat.title}`}
                            value={editingTitle}
                            maxLength={200}
                            onChange={(event) => setEditingTitle(event.target.value)}
                            onKeyDown={(event) => {
                              if (event.key === 'Escape') setEditingId('')
                            }}
                            autoFocus
                          />
                          <button type="submit" className="icon-btn subtle" aria-label="Save title">
                            <Icon name="check" size={14} />
                          </button>
                          <button
                            type="button"
                            className="icon-btn subtle"
                            onClick={() => setEditingId('')}
                            aria-label="Cancel rename"
                          >
                            <Icon name="x" size={14} />
                          </button>
                        </form>
                      ) : (
                        <>
                          <button
                            type="button"
                            className="nb-switch-item"
                            onClick={() => onOpenNotebook(chat)}
                            aria-current={active ? 'page' : undefined}
                            title={chat.title}
                          >
                            <span>{chat.title}</span>
                          </button>
                          <div className="nb-switch-actions">
                            <button
                              type="button"
                              className="icon-btn subtle"
                              onClick={() => startRename(chat)}
                              aria-label={`Rename ${chat.title}`}
                              title="Rename notebook"
                            >
                              <Icon name="edit" size={13} />
                            </button>
                            <button
                              type="button"
                              className="icon-btn subtle danger"
                              onClick={() => onDeleteNotebook(chat)}
                              aria-label={`Delete ${chat.title}`}
                              title="Delete notebook"
                            >
                              <Icon name="trash" size={13} />
                            </button>
                          </div>
                        </>
                      )}
                    </li>
                  )
                })}
              </ul>
            </section>
          </div>
        ) : (
          <div className="sidebar-collapsed-icons">
            <button
              type="button"
              className="icon-btn"
              onClick={onCreateNotebook}
              aria-label="New notebook"
              title="New notebook"
            >
              <Icon name="plus" size={17} />
            </button>
            <button
              type="button"
              className="icon-btn"
              onClick={onUploadClick}
              aria-label="Upload PDF"
              title="Upload PDF"
              disabled={Boolean(uploading)}
            >
              <Icon name="upload" size={17} />
            </button>
            <button
              type="button"
              className="icon-btn"
              onClick={onHome}
              aria-label="All notebooks"
              title="All notebooks"
            >
              <Icon name="folder" size={17} />
            </button>
          </div>
        )}

        <div className="sidebar-footer">
          {!collapsed ? (
            <>
              <div className="sidebar-user" title={user.email}>
                <span className="avatar-chip">{initials(user.email)}</span>
                <span className="sidebar-user-email">{user.email}</span>
              </div>
              <div className="sidebar-footer-btns">
                <button
                  type="button"
                  className="icon-btn"
                  onClick={onToggleTheme}
                  aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                  title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
                >
                  <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={16} />
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={onLogout}
                  aria-label="Sign out"
                  title="Sign out"
                >
                  <Icon name="logout" size={16} />
                </button>
              </div>
            </>
          ) : (
            <>
              <button
                type="button"
                className="icon-btn"
                onClick={onToggleTheme}
                aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
              >
                <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={16} />
              </button>
              <button
                type="button"
                className="icon-btn"
                onClick={onLogout}
                aria-label="Sign out"
                title="Sign out"
              >
                <Icon name="logout" size={16} />
              </button>
            </>
          )}
        </div>
      </aside>
    </>
  )
}

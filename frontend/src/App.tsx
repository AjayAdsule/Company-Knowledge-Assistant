import { useLocation, useMatch, useNavigate } from 'react-router-dom'
import { GoogleOAuthProvider } from '@react-oauth/google'
import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode, type RefObject } from 'react'
import { keys, queryClient, useWorkspace, useWorkspaceMutations, useIndexingJob } from './queries'
import AuthScreen from './AuthScreen'
import { ApiError, api, clearSession, getAccessToken, googleClientId, saveAccessToken } from './api'
import type { Chat, ChatDocument, ChatMessage, User } from './types'

type NotebookTab = 'sources' | 'chat' | 'studio'
type AuthMode = 'login' | 'signup'

const studioTools = [
  { icon: '◉', title: 'Audio overview', tone: 'audio' },
  { icon: '▤', title: 'Slide deck', tone: 'slides' },
  { icon: '▣', title: 'Video overview', tone: 'video' },
  { icon: '⌘', title: 'Mind map', tone: 'map' },
  { icon: '▧', title: 'Reports', tone: 'report' },
  { icon: '▤', title: 'Flashcards', tone: 'cards' },
  { icon: '?', title: 'Quiz', tone: 'quiz' },
  { icon: '▥', title: 'Infographic', tone: 'info' },
  { icon: '⌘', title: 'Sites', tone: 'sites' },
  { icon: '▱', title: 'Comics', tone: 'comics' },
]

function BrandMark() {
  return <span className="brand-mark" aria-hidden="true"><span /></span>
}

function App() {
  const [user, setUser] = useState<User | null>(null)
  const navigate = useNavigate()
  const location = useLocation()
  const notebookRoute = useMatch('/notebooks/:chatId/:tab?')
  const routeChatId = notebookRoute?.params.chatId ?? ''
  const routeTab = notebookRoute?.params.tab ?? 'chat'
  const validTab = ['sources', 'chat', 'studio'].includes(routeTab)
  const tab = routeTab as NotebookTab
  function setTab(next: NotebookTab) { navigate(`/notebooks/${routeChatId}/${next}`) }
  const [authBusy, setAuthBusy] = useState(false)
  const [authMessage, setAuthMessage] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [draft, setDraft] = useState('')
  const [answering, setAnswering] = useState(false)
  const [uploading, setUploading] = useState('')
  const [uploadStatus, setUploadStatus] = useState('')
  const [notebookSearch, setNotebookSearch] = useState('')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const messageList = useRef<HTMLDivElement>(null)

  const owner = user?.id ?? ''
  const chatId = routeChatId
  const workspace = useWorkspace(owner, chatId)
  const mutations = useWorkspaceMutations()
  const chats = workspace.chats.data ?? []
  const activeChat = chats.find(chat => chat.chat_id === routeChatId) ?? null
  const documents = workspace.documents.data ?? []
  const [pending, setPending] = useState<ChatMessage[]>([])
  const messages = [...(workspace.messages.data ?? []), ...pending]
  const stream = useRef<AbortController | null>(null)
  const [streamStatus, setStreamStatus] = useState('')
  const [job, setJob] = useState<{ id: string; chat: string; filename: string } | null>(null)
  const currentView = useRef({ owner, chatId })
  currentView.current = { owner, chatId }
  const indexing = useIndexingJob(owner, job?.id ?? '')

  useEffect(() => {
    const error = workspace.chats.error || workspace.documents.error || workspace.messages.error || indexing.error
    if (error) handleRequestError(error)
  }, [workspace.chats.error, workspace.documents.error, workspace.messages.error, indexing.error])

  useEffect(() => {
    if (!job) return
    if (indexing.error || indexing.data?.status === 'failed') {
      setUploadStatus('Indexing failed. Reopen Sources to check the document.')
      setUploading('')
      setJob(null)
    } else if (indexing.data?.status === 'completed') {
      void queryClient.invalidateQueries({ queryKey: keys.documents(owner, job.chat) })
      setUploadStatus(`${job.filename} is ready to use.`)
      setUploading('')
      setJob(null)
    }
  }, [indexing.data, indexing.error, job, owner])

  useEffect(() => () => { stream.current?.abort() }, [])
  useEffect(() => {
    cancelAnswer()
    setDraft('')
    setNotice('')
    if (owner && routeChatId) {
      void queryClient.invalidateQueries({ queryKey: keys.messages(owner, routeChatId) })
    }
  }, [location.pathname, owner])

  function cancelAnswer() {
    stream.current?.abort()
    stream.current = null
    setAnswering(false)
    setPending([])
    setStreamStatus('')
  }

  const visibleChats = useMemo(() => {
    const query = notebookSearch.trim().toLowerCase()
    if (!query) return chats
    return chats.filter((chat) => chat.title.toLowerCase().includes(query))
  }, [chats, notebookSearch])

  useEffect(() => {
    if (!getAccessToken()) {
      setLoading(false)
      return
    }
    let current = true
    async function restoreSession() {
      try {
        const signedInUser = await api.me()
        if (!current) return
        setUser(signedInUser)
      } catch (error) {
        clearSession()
        if (current) setAuthMessage(errorMessage(error))
      } finally {
        if (current) setLoading(false)
      }
    }
    void restoreSession()
    return () => { current = false }
  }, [])

  useEffect(() => {
    const container = messageList.current
    if (container) container.scrollTop = container.scrollHeight
  }, [messages, answering, tab])

  async function finishSignIn() {
    const signedInUser = await api.me()
    setUser(signedInUser)
    setPending([])
    setNotice('')
  }

  async function signInWithEmail(mode: AuthMode, email: string, password: string) {
    setAuthBusy(true)
    setAuthMessage('')
    try {
      if (mode === 'signup') await api.register(email, password)
      saveAccessToken(await api.login(email, password))
      await finishSignIn()
    } catch (error) {
      clearSession()
      setAuthMessage(errorMessage(error))
    } finally {
      setAuthBusy(false)
    }
  }

  async function signInWithGoogle(credential: string) {
    setAuthBusy(true)
    setAuthMessage('')
    try {
      saveAccessToken(await api.googleLogin(credential))
      await finishSignIn()
    } catch (error) {
      clearSession()
      setAuthMessage(errorMessage(error))
    } finally {
      setAuthBusy(false)
    }
  }

  async function openNotebook(chat: Chat) {
    navigate(`/notebooks/${chat.chat_id}/chat`)
    setNotice('')
    setUploadStatus('')
    cancelAnswer()
    setDraft('')
  }

  async function createNotebook() {
    setNotice('')
    try {
      const chat = await mutations.create.mutateAsync('Untitled notebook')
      if (currentView.current.owner !== owner) return
      await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
      await openNotebook(chat)
    } catch (error) {
      handleRequestError(error)
    }
  }

  async function renameNotebook(title: string) {
    if (!activeChat) return
    try {
      await mutations.rename.mutateAsync({ chat: activeChat.chat_id, title })
      if (currentView.current.owner !== owner) return
      await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
    } catch (error) {
      handleRequestError(error)
    }
  }

  async function returnHome() {
    navigate('/')
    cancelAnswer()
    setDraft('')
    setNotice('')
    setMobileMenuOpen(false)
  }

  async function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || !activeChat || answering) return
    const optimisticMessage: ChatMessage = {
      id: `pending-${Date.now()}`,
      chat_id: activeChat.chat_id,
      role: 'user',
      content: question,
      created_at: new Date().toISOString(),
    }
    const controller = new AbortController()
    stream.current = controller
    setPending([optimisticMessage])
    setDraft('')
    setAnswering(true)
    setNotice('')
    try {
      const result = await mutations.answer.mutateAsync({
        chat: chatId, question, signal: controller.signal,
        progress: (text, status) => {
          if (controller.signal.aborted) return
          setStreamStatus(status)
          setPending(text ? [optimisticMessage, { ...optimisticMessage, id: 'streaming-answer', role: 'assistant', content: text }] : [optimisticMessage])
        },
      })
      if (controller.signal.aborted) return
      queryClient.setQueryData<ChatMessage[]>(keys.messages(owner, chatId), current => [
        ...(current ?? []), optimisticMessage,
        { ...optimisticMessage, id: `answer-${Date.now()}`, role: 'assistant', content: result.answer, citations: result.citations },
      ])
      setPending([])
      await queryClient.invalidateQueries({ queryKey: keys.messages(owner, chatId) })
    } catch (error) {
      if (!controller.signal.aborted) {
        setPending([])
        setDraft(question)
        handleRequestError(error)
        void queryClient.invalidateQueries({ queryKey: keys.messages(owner, chatId) })
      }
    } finally {
      if (stream.current === controller) {
        stream.current = null
        setAnswering(false)
        setStreamStatus('')
      }
    }
  }

  function chooseFile() {
    if (!activeChat) return
    fileInput.current?.click()
  }

  async function uploadPdf(file: File | undefined) {
    if (!file || !activeChat || uploading) return
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
      setNotice('Choose a PDF file to add it to this notebook.')
      return
    }
    setUploading(file.name)
    setUploadStatus('Uploading and adding to your notebook…')
    setNotice('')
    try {
      const queued = await mutations.upload.mutateAsync({ chat: activeChat.chat_id, file })
      if (currentView.current.owner !== owner) return
      setUploadStatus(`Indexing ${queued.filename}…`)
      setJob({ id: queued.job_id, chat: activeChat.chat_id, filename: queued.filename })
      if (currentView.current.chatId === chatId) setTab('sources')
    } catch (error) {
      setUploadStatus('')
      setUploading('')
      handleRequestError(error)
    } finally {
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  function logout() {
    navigate('/', { replace: true })
    cancelAnswer()
    setJob(null)
    setUploading('')
    queryClient.clear()
    clearSession()
    setUser(null)
    setPending([])
    setNotice('')
    setAuthMessage('')
  }

  function handleRequestError(error: unknown) {
    if (error instanceof ApiError && error.status === 401) {
      logout()
      setAuthMessage('Your session expired. Please sign in again.')
      return
    }
    setNotice(errorMessage(error))
  }

  if (loading) {
    return <main className="startup-screen"><BrandMark /><span>Opening your notebooks…</span></main>
  }

  if (!user) {
    const authView = <AuthScreen busy={authBusy} googleEnabled={Boolean(googleClientId)} message={authMessage} onEmailSubmit={signInWithEmail} onGoogleCredential={signInWithGoogle} />
    return googleClientId ? <GoogleOAuthProvider clientId={googleClientId}>{authView}</GoogleOAuthProvider> : authView
  }

  if (location.pathname !== '/' && (!notebookRoute || !validTab)) {
    return <main className="startup-screen"><h1>Page not found</h1><button onClick={() => navigate('/')}>All notebooks</button></main>
  }
  if (routeChatId && workspace.chats.isPending) {
    return <main className="startup-screen" role="status">Opening notebook…</main>
  }
  if (routeChatId && !activeChat) {
    return <main className="startup-screen"><h1>{workspace.chats.error ? 'Unable to load notebook' : 'Notebook not found'}</h1><p>{workspace.chats.error ? errorMessage(workspace.chats.error) : 'This notebook is unavailable to your account.'}</p><button onClick={() => navigate('/')}>All notebooks</button></main>
  }

  if (!activeChat) {
    return (
      <div className="app-frame home-frame">
        <Header user={user} onHome={returnHome} onLogout={logout} />
        <main className="home-content">
          <div className="home-heading">
            <div><div className="welcome-label">YOUR WORKSPACE</div><h1>Your notebooks</h1><p>Bring your work documents together and get answers grounded in your sources.</p></div>
            <button className="primary-button" onClick={() => void createNotebook()}><span>＋</span> New notebook</button>
          </div>
          <div className="notebook-search"><Icon name="search" /><input aria-label="Search notebooks" placeholder="Search your notebooks" value={notebookSearch} onChange={(event) => setNotebookSearch(event.target.value)} /></div>
          {visibleChats.length ? (
            <div className="notebook-grid">
              {visibleChats.map((chat, index) => <button className="notebook-card" key={chat.chat_id} onClick={() => void openNotebook(chat)}>
                <div className={`notebook-card-art art-${index % 4}`}><span className="card-art-book">▰</span><span className="card-art-lines" /></div>
                <div className="notebook-card-copy"><div><strong>{chat.title}</strong><span className="card-menu">···</span></div><span>Notebook · Updated {formatDate(chat.created_at)}</span></div>
              </button>)}
            </div>
          ) : (
            <div className="home-empty"><span className="empty-icon"><Icon name="book" size={25} /></span><h2>{notebookSearch ? 'No matching notebooks' : 'Start with a notebook'}</h2><p>{notebookSearch ? 'Try another title.' : 'Create a notebook, add PDFs, and ask questions with answers grounded in your documents.'}</p>{!notebookSearch && <button className="outline-button" onClick={() => void createNotebook()}>Create your first notebook</button>}</div>
          )}
          {notice && <div className="toast-message" role="status">{notice}<button onClick={() => setNotice('')} aria-label="Dismiss">×</button></div>}
        </main>
      </div>
    )
  }

  return (
    <div className="app-frame notebook-frame">
      <Header user={user} onHome={returnHome} onLogout={logout} notebookTitle={activeChat.title} onRename={renameNotebook} onUpload={chooseFile} />
      <nav className="notebook-tabs" aria-label="Notebook sections">
        <div className="tabs-spacer" />
        <div className="tab-switcher" role="tablist">
          <button role="tab" aria-selected={tab === 'sources'} className={tab === 'sources' ? 'active' : ''} onClick={() => setTab('sources')}><Icon name="file" size={16} /> Sources <span>{documents.length}</span></button>
          <button role="tab" aria-selected={tab === 'chat'} className={tab === 'chat' ? 'active' : ''} onClick={() => setTab('chat')}><Icon name="chat" size={16} /> Chat</button>
          <button role="tab" aria-selected={tab === 'studio'} className={tab === 'studio' ? 'active' : ''} onClick={() => setTab('studio')}><Icon name="spark" size={16} /> Studio</button>
        </div>
        <div className="tabs-actions"><button className="quiet-action" onClick={() => setNotice('Notebook sharing will be added after account and sharing rules are defined.')}><Icon name="share" size={17} /> Share</button><button className="round-action" aria-label="Notebook options" onClick={() => setMobileMenuOpen(!mobileMenuOpen)}><Icon name="more" size={17} /></button></div>
      </nav>

      {mobileMenuOpen && <div className="notebook-menu"><button onClick={() => void returnHome()}>All notebooks</button><button onClick={logout}>Sign out</button></div>}
      {notice && <div className="workspace-notice" role="status"><span>{notice}</span><button onClick={() => setNotice('')} aria-label="Dismiss notice">×</button></div>}

      {tab === 'sources' && <SourcesView documents={documents} onAdd={chooseFile} uploading={uploading} uploadStatus={uploadStatus} />}
      {tab === 'chat' && answering && <div role="status" className="workspace-notice">{streamStatus || 'Preparing your answer…'}<button onClick={() => { cancelAnswer(); setNotice('Stopped receiving. The server may still save the answer; reopen this notebook to refresh history.') }}>Stop receiving</button></div>}
      {tab === 'chat' && workspace.messages.isLoading && <p role="status">Loading messages…</p>}
      {tab === 'chat' && <ChatView title={activeChat.title} documents={documents} messages={messages} draft={draft} answering={answering} onDraftChange={setDraft} onSubmit={submitQuestion} onAddSource={chooseFile} messageList={messageList} />}
      {tab === 'studio' && <StudioView />}

      <input ref={fileInput} className="hidden-file-input" type="file" accept="application/pdf,.pdf" onChange={(event) => void uploadPdf(event.target.files?.[0])} />
    </div>
  )
}

function Header({ user, notebookTitle, onHome, onLogout, onRename, onUpload }: { user: User; notebookTitle?: string; onHome: () => void; onLogout: () => void; onRename?: (title: string) => void; onUpload?: () => void }) {
  const [accountOpen, setAccountOpen] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const [titleDraft, setTitleDraft] = useState(notebookTitle ?? '')
  useEffect(() => setTitleDraft(notebookTitle ?? ''), [notebookTitle])

  function submitRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const title = titleDraft.trim()
    if (title && title !== notebookTitle) onRename?.(title)
    setRenaming(false)
  }

  return (
    <header className="topbar">
      <button className="brand-lockup" onClick={() => void onHome()} aria-label="Open all notebooks"><BrandMark /><span>Notebook</span></button>
      {notebookTitle && <div className="topbar-notebook-title"><span className="title-divider">/</span>{renaming ? <form className="title-edit-form" onSubmit={submitRename}><input aria-label="Notebook title" value={titleDraft} maxLength={200} onChange={(event) => setTitleDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Escape') setRenaming(false) }} autoFocus /><button type="submit" aria-label="Save notebook title">✓</button></form> : <><span className="header-title-text">{notebookTitle}</span><button className="edit-title-button" onClick={() => setRenaming(true)} aria-label="Rename notebook"><Icon name="edit" size={14} /></button></>}</div>}
      <div className="topbar-spacer" />
      {notebookTitle && <button className="topbar-icon-button" onClick={onUpload} aria-label="Add a source"><Icon name="plus" size={20} /></button>}
      <button className="topbar-icon-button topbar-search" aria-label="Search"><Icon name="search" size={19} /></button>
      <button className="topbar-icon-button" aria-label="Settings"><Icon name="settings" size={18} /></button>
      <div className="account-control"><button className="account-avatar" aria-label="Account menu" onClick={() => setAccountOpen(!accountOpen)}>{initials(user.email)}</button>{accountOpen && <div className="account-menu"><span>{user.email}</span><button onClick={onLogout}>Sign out</button></div>}</div>
    </header>
  )
}

function SourcesView({ documents, onAdd, uploading, uploadStatus }: { documents: ChatDocument[]; onAdd: () => void; uploading: string; uploadStatus: string }) {
  return (
    <main className="source-view">
      <div className="source-action-row"><button className="source-pill" onClick={onAdd}><Icon name="plus" size={17} /> Add sources</button><button className="source-pill muted-pill" disabled title="Notes are not supported by the RAG backend yet"><Icon name="plus" size={17} /> Create note</button></div>
      {uploadStatus && <div className="upload-progress" role="status"><span className={uploading ? 'spinner' : 'success-mark'} />{uploadStatus}</div>}
      {documents.length ? <div className="source-results"><div className="source-results-heading"><div><h1>Sources</h1><p>{documents.length} {documents.length === 1 ? 'source' : 'sources'} in this notebook</p></div><button className="outline-button" onClick={onAdd}><Icon name="plus" size={15} /> Add source</button></div>{documents.map((document, index) => <div className="document-row" key={document.document_id}><div className="pdf-icon">PDF</div><div className="document-details"><strong>{document.filename}</strong><span>PDF document · Added to this notebook</span></div><span className="source-number">{String(index + 1).padStart(2, '0')}</span><button className="round-action" aria-label={`Options for ${document.filename}`}><Icon name="more" size={17} /></button></div>)}</div> : <div className="source-empty"><div className="empty-folder"><Icon name="folder" size={28} /></div><h2>Add sources</h2><p>Add PDF files, then ask questions or create something based on those sources.</p><button className="text-button" onClick={onAdd}>Add a source</button></div>}
      <div className="source-footnote"><Icon name="spark" size={15} /> Your chat answers are grounded in the sources you add here.</div>
    </main>
  )
}

function ChatView({ title, documents, messages, draft, answering, onDraftChange, onSubmit, onAddSource, messageList }: { title: string; documents: ChatDocument[]; messages: ChatMessage[]; draft: string; answering: boolean; onDraftChange: (value: string) => void; onSubmit: (event: FormEvent<HTMLFormElement>) => void; onAddSource: () => void; messageList: RefObject<HTMLDivElement | null> }) {
  return (
    <main className="chat-view">
      <div className="conversation-scroll" ref={messageList}>
        <div className="notebook-intro"><div className="notebook-cover"><Icon name="book" size={28} /></div><h1>{title}</h1><p>{documents.length} {documents.length === 1 ? 'source' : 'sources'}</p></div>
        {messages.length === 0 ? <div className="chat-empty-state"><div className="empty-chat-icon"><Icon name="spark" size={22} /></div><div className="starter-question">What would you like to understand?</div><p>{documents.length ? 'Ask a question and get an answer with references from your sources.' : 'Add a PDF in Sources to give your conversation something to work from.'}</p>{!documents.length && <button className="text-button" onClick={onAddSource}><Icon name="plus" size={15} /> Add a source</button>}</div> : <div className="message-thread">{messages.map((message) => <article className={`message-row ${message.role}`} key={message.id}><div className={`message-avatar ${message.role}`}>{message.role === 'assistant' ? <Icon name="spark" size={17} /> : <span>You</span>}</div><div className="message-content">{message.role === 'user' ? <div className="user-bubble"><p className="message-text">{message.content}</p></div> : <>{message.id === 'streaming-answer' && <div className="provisional-label" role="status">Generating · not yet validated</div>}<p className="message-text">{message.content}</p>{message.citations?.length ? <div className="citation-list">{message.citations.map((citation, index) => <span className="citation-chip" key={`${citation.source}-${citation.page}-${index}`}><span>{index + 1}</span>{citation.source}<small>p. {citation.page}</small></span>)}</div> : null}{message.id !== 'streaming-answer' && <div className="message-tools"><button aria-label="Copy response" title="Copy response" onClick={() => void navigator.clipboard?.writeText(message.content)}><Icon name="copy" size={15} /></button><button aria-label="Helpful response" title="Helpful response"><Icon name="thumb" size={15} /></button><span>Notebook answers can make mistakes. Verify important details.</span></div>}</>}</div></article>)}</div>}
        {answering && !messages.some(message => message.id === 'streaming-answer') && <div className="message-row assistant pending-answer"><div className="message-avatar assistant"><Icon name="spark" size={17} /></div><div className="thinking-indicator"><span /><span /><span /> Searching your sources…</div></div>}
      </div>
      <div className="chat-composer-wrap"><form className="chat-composer" onSubmit={onSubmit}><textarea aria-label="Ask a question or create something" placeholder="Ask a question about your sources…" value={draft} onChange={(event) => onDraftChange(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} rows={1} /><div className="composer-controls"><button type="button" className="composer-attach" aria-label="Add source" onClick={onAddSource}><Icon name="tune" size={17} /></button><span className="composer-source-count"><Icon name="file" size={14} /> {documents.length} sources</span><button type="submit" className="composer-send" aria-label="Send question" disabled={!draft.trim() || answering}><Icon name="send" size={17} /></button></div></form><div className="chat-disclaimer">Notebook answers can make mistakes, so double-check them.</div></div>
    </main>
  )
}

function StudioView() {
  return <main className="studio-view"><section className="studio-language-banner">Create study materials from your notebook sources.</section><div className="studio-grid">{studioTools.map((tool) => <button className="studio-tool" key={tool.title} disabled><span className={`studio-tool-icon ${tool.tone}`}>{tool.icon}</span><strong>{tool.title}</strong><span className="coming-soon">Coming soon</span></button>)}</div><div className="studio-empty"><span className="studio-wand">✣</span><h2>Your study materials will show up here</h2><p>Audio, slide, and study tools are planned for a later integration.</p></div></main>
}

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true as const }
  const paths: Record<string, ReactNode> = {
    plus: <path d="M12 5v14M5 12h14" />,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="M19.4 15a7.8 7.8 0 0 0 .1-6l1.3-1-1.8-3.1-1.6.5a7.4 7.4 0 0 0-5.2-3L11.5.9H8.1l-.6 1.5a7.4 7.4 0 0 0-4.3 3l-1.7-.2L0 8.3l1.2 1.4a7.8 7.8 0 0 0 .3 5.3l-1 1.4 1.8 3.1 1.8-.4a7.4 7.4 0 0 0 4.5 2.4l.7 1.5h3.5l.6-1.6a7.4 7.4 0 0 0 4.4-2.9l1.8.2 1.7-3.1-1.4-1.3Z" transform="translate(1 0) scale(.92)" /></>,
    file: <><path d="M6 3h8l4 4v14H6z" /><path d="M14 3v5h5M9 13h6M9 16h6" /></>,
    chat: <><path d="M20 11.5a7.5 7.5 0 0 1-8 7.5 8.5 8.5 0 0 1-4-.9L3 20l1.3-4A7.4 7.4 0 0 1 4 12c0-4.2 3.6-7.5 8-7.5s8 2.8 8 7Z" /></>,
    spark: <><path d="m12 3 1.9 5.8L20 11l-6.1 2.1L12 19l-2-5.9L4 11l6-2.2L12 3Z" /><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" /></>,
    share: <><circle cx="18" cy="5" r="3" /><circle cx="6" cy="12" r="3" /><circle cx="18" cy="19" r="3" /><path d="m8.7 10.6 6.6-4.2m-6.6 7.1 6.6 4.2" /></>,
    more: <><circle cx="5" cy="12" r=".8" /><circle cx="12" cy="12" r=".8" /><circle cx="19" cy="12" r=".8" /></>,
    book: <><path d="M5 4.8A2.8 2.8 0 0 1 7.8 2H20v17H7.8A2.8 2.8 0 0 0 5 21.8V4.8Z" /><path d="M5 5v17M9 6h7" /></>,
    folder: <><path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H10l2 2h7.5A1.5 1.5 0 0 1 21 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5v-11Z" /></>,
    copy: <><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" /></>,
    thumb: <><path d="M7 10v11H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3ZM7 10l4-7a2 2 0 0 1 2 2v4h5a2 2 0 0 1 2 2l-1.3 8a2 2 0 0 1-2 2H7" /></>,
    send: <><path d="m21 3-7.2 18-3.6-7.2L3 10.2 21 3Z" /><path d="m10.2 13.8 4.5-4.5" /></>,
    edit: <><path d="m15 5 4 4M4 20l4-.8L19.6 7.6a2.8 2.8 0 0 0-4-4L4.8 15.2 4 20Z" /></>,
    tune: <><path d="M4 6h16M4 12h16M4 18h16" /><circle cx="9" cy="6" r="2" fill="white" /><circle cx="15" cy="12" r="2" fill="white" /><circle cx="10" cy="18" r="2" fill="white" /></>,
  }
  return <svg {...common}>{paths[name] ?? null}</svg>
}

function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message
  return 'Something went wrong. Please try again.'
}

function initials(email: string): string {
  return email.split('@')[0].split(/[._-]/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join('') || 'U'
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric' }).format(new Date(value))
}

export default App

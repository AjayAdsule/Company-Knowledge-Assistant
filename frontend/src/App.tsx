import { Navigate, useLocation, useMatch, useNavigate } from 'react-router-dom'
import { GoogleOAuthProvider } from '@react-oauth/google'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { keys, queryClient, useWorkspace, useWorkspaceMutations, useIndexingJob } from './queries'
import AuthScreen from './AuthScreen'
import { ApiError, api, clearSession, getAccessToken, googleClientId, saveAccessToken } from './api'
import type { Chat, ChatMessage, SearchStrategies, User } from './types'
import { BrandMark, Icon } from './components/Icons'
import { HomeView } from './components/HomeView'
import { Sidebar } from './components/Sidebar'
import { ChatPane } from './components/ChatPane'
import { StudioView } from './components/StudioView'

type NotebookTab = 'sources' | 'chat' | 'studio'
type AuthMode = 'login' | 'signup'
type ThemeMode = 'light' | 'dark'

const DEFAULT_STRATEGIES: SearchStrategies = {
  include_rewrite: true,
  include_step_back: true,
  include_subquestions: false,
  include_hyde: true,
}

function getInitialTheme(): ThemeMode {
  try {
    const saved = localStorage.getItem('pn_theme')
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    // ignore storage access issues
  }
  return 'light'
}

function getInitialStrategies(): SearchStrategies {
  try {
    const raw = localStorage.getItem('pn_strategies')
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<SearchStrategies>
      if (parsed && typeof parsed === 'object') {
        return {
          include_rewrite:
            typeof parsed.include_rewrite === 'boolean'
              ? parsed.include_rewrite
              : DEFAULT_STRATEGIES.include_rewrite,
          include_step_back:
            typeof parsed.include_step_back === 'boolean'
              ? parsed.include_step_back
              : DEFAULT_STRATEGIES.include_step_back,
          include_subquestions:
            typeof parsed.include_subquestions === 'boolean'
              ? parsed.include_subquestions
              : DEFAULT_STRATEGIES.include_subquestions,
          include_hyde:
            typeof parsed.include_hyde === 'boolean'
              ? parsed.include_hyde
              : DEFAULT_STRATEGIES.include_hyde,
        }
      }
    }
  } catch {
    // ignore storage access or JSON parse issues
  }
  return DEFAULT_STRATEGIES
}

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [theme, setTheme] = useState<ThemeMode>(getInitialTheme)
  const navigate = useNavigate()
  const location = useLocation()
  const notebookRoute = useMatch('/notebooks/:chatId/:tab?')
  const routeChatId = notebookRoute?.params.chatId ?? ''
  const routeTab = notebookRoute?.params.tab ?? 'chat'
  const validTab = ['sources', 'chat', 'studio'].includes(routeTab)
  const tab = routeTab as NotebookTab

  const isLoginRoute = location.pathname === '/login'
  const isSignupRoute = location.pathname === '/signup'
  const isAuthRoute = isLoginRoute || isSignupRoute
  const redirectTarget =
    (location.state as { from?: string } | null)?.from || '/'

  const [authBusy, setAuthBusy] = useState(false)
  const [authMessage, setAuthMessage] = useState('')
  const [titleMenuOpen, setTitleMenuOpen] = useState(false)
  const titleMenuRef = useRef<HTMLDivElement>(null)
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [draft, setDraft] = useState('')
  const [answering, setAnswering] = useState(false)
  const [uploading, setUploading] = useState('')
  const [uploadStatus, setUploadStatus] = useState('')
  const [notebookSearch, setNotebookSearch] = useState('')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const [titleDraft, setTitleDraft] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<Chat | null>(null)
  const [deleting, setDeleting] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const messageList = useRef<HTMLDivElement>(null)

  const owner = user?.id ?? ''
  const chatId = routeChatId
  const workspace = useWorkspace(owner, chatId)
  const mutations = useWorkspaceMutations()
  const chats = workspace.chats.data ?? []
  const activeChat = chats.find((chat) => chat.chat_id === routeChatId) ?? null
  const documents = workspace.documents.data ?? []
  const [pending, setPending] = useState<ChatMessage[]>([])
  const messages = [...(workspace.messages.data ?? []), ...pending]
  const stream = useRef<AbortController | null>(null)
  const [streamStatus, setStreamStatus] = useState('')
  const [strategies, setStrategies] = useState<SearchStrategies>(getInitialStrategies)
  const [job, setJob] = useState<{ id: string; chat: string; filename: string } | null>(null)
  const currentView = useRef({ owner, chatId })
  currentView.current = { owner, chatId }
  const indexing = useIndexingJob(owner, job?.id ?? '')

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try {
      localStorage.setItem('pn_theme', theme)
    } catch {
      // ignore storage errors
    }
  }, [theme])

  useEffect(() => {
    try {
      localStorage.setItem('pn_strategies', JSON.stringify(strategies))
    } catch {
      // ignore storage errors
    }
  }, [strategies])

  function toggleTheme() {
    setTheme((current) => (current === 'dark' ? 'light' : 'dark'))
  }

  function setTab(next: NotebookTab) {
    navigate(`/notebooks/${routeChatId}/${next}`)
  }

  useEffect(() => {
    setTitleDraft(activeChat?.title ?? '')
    setRenaming(false)
  }, [activeChat?.chat_id, activeChat?.title])

  useEffect(() => {
    if (tab === 'sources') {
      setSidebarCollapsed(false)
      if (window.matchMedia('(max-width: 960px)').matches) {
        setMobileSidebarOpen(true)
      }
    }
  }, [tab, routeChatId])

  useEffect(() => {
    const error = workspace.chats.error || workspace.documents.error || workspace.messages.error || indexing.error
    if (error) handleRequestError(error)
  }, [workspace.chats.error, workspace.documents.error, workspace.messages.error, indexing.error])

  useEffect(() => {
    if (!job) return
    if (indexing.error || indexing.data?.status === 'failed') {
      if (currentView.current.chatId === job.chat) {
        setUploadStatus('Indexing failed. Try uploading again or check the file.')
      }
      setUploading('')
      setJob(null)
    } else if (indexing.data?.status === 'completed') {
      void queryClient.invalidateQueries({ queryKey: keys.documents(owner, job.chat) })
      if (currentView.current.chatId === job.chat) {
        setUploadStatus(`${job.filename} is ready.`)
      }
      setUploading('')
      setJob(null)
    }
  }, [indexing.data, indexing.error, job, owner])

  useEffect(() => () => { stream.current?.abort() }, [])

  useEffect(() => {
    setUploadStatus('')
  }, [routeChatId, owner])

  useEffect(() => {
    cancelAnswer()
    setDraft('')
    setNotice('')
    if (owner && routeChatId) {
      void queryClient.invalidateQueries({ queryKey: keys.messages(owner, routeChatId) })
    }
  }, [location.pathname, owner])

  useEffect(() => {
    if (!titleMenuOpen) return
    function handleOutside(event: MouseEvent) {
      if (titleMenuRef.current && !titleMenuRef.current.contains(event.target as Node)) {
        setTitleMenuOpen(false)
      }
    }
    function handleEsc(event: KeyboardEvent) {
      if (event.key === 'Escape') setTitleMenuOpen(false)
    }
    document.addEventListener('mousedown', handleOutside)
    document.addEventListener('keydown', handleEsc)
    return () => {
      document.removeEventListener('mousedown', handleOutside)
      document.removeEventListener('keydown', handleEsc)
    }
  }, [titleMenuOpen])

  useEffect(() => {
    setTitleMenuOpen(false)
  }, [location.pathname])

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
    const safeTarget =
      redirectTarget.startsWith('/') &&
      !redirectTarget.startsWith('/login') &&
      !redirectTarget.startsWith('/signup')
        ? redirectTarget
        : '/'
    navigate(safeTarget, { replace: true })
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

  function openNotebook(chat: Chat) {
    navigate(`/notebooks/${chat.chat_id}/chat`)
    setNotice('')
    setUploadStatus('')
    setMobileSidebarOpen(false)
    cancelAnswer()
    setDraft('')
  }

  async function createNotebook() {
    setNotice('')
    try {
      const chat = await mutations.create.mutateAsync('Untitled notebook')
      if (currentView.current.owner !== owner) return
      await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
      openNotebook(chat)
    } catch (error) {
      handleRequestError(error)
    }
  }

  async function renameNotebook(targetChatId: string, title: string) {
    try {
      await mutations.rename.mutateAsync({ chat: targetChatId, title })
      if (currentView.current.owner !== owner) return
      await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
    } catch (error) {
      handleRequestError(error)
    }
  }

  async function confirmDeleteNotebook() {
    if (!deleteTarget || deleting) return
    const targetId = deleteTarget.chat_id
    setDeleting(true)
    setNotice('')
    try {
      await mutations.remove.mutateAsync(targetId)
      if (currentView.current.owner !== owner) return
      queryClient.removeQueries({ queryKey: keys.documents(owner, targetId) })
      queryClient.removeQueries({ queryKey: keys.messages(owner, targetId) })
      await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
      setDeleteTarget(null)
      if (routeChatId === targetId) {
        cancelAnswer()
        setDraft('')
        navigate('/', { replace: true })
      }
    } catch (error) {
      handleRequestError(error)
    } finally {
      setDeleting(false)
    }
  }

  function submitRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = titleDraft.trim()
    if (next && activeChat && next !== activeChat.title) {
      void renameNotebook(activeChat.chat_id, next)
    }
    setRenaming(false)
  }

  function returnHome() {
    navigate('/')
    cancelAnswer()
    setDraft('')
    setNotice('')
    setUploadStatus('')
    setMobileSidebarOpen(false)
  }

  async function sendQuestion(questionText: string) {
    const question = questionText.trim()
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
        chat: chatId,
        question,
        strategies,
        signal: controller.signal,
        progress: (text, status) => {
          if (controller.signal.aborted) return
          setStreamStatus(status)
          setPending(
            text
              ? [
                  optimisticMessage,
                  {
                    ...optimisticMessage,
                    id: 'streaming-answer',
                    role: 'assistant',
                    content: text,
                  },
                ]
              : [optimisticMessage],
          )
        },
      })
      if (controller.signal.aborted) return
      queryClient.setQueryData<ChatMessage[]>(keys.messages(owner, chatId), (current) => [
        ...(current ?? []),
        optimisticMessage,
        {
          ...optimisticMessage,
          id: `answer-${Date.now()}`,
          role: 'assistant',
          content: result.answer,
          citations: result.citations,
          chunks: result.chunks,
        },
      ])
      setPending([])
      await queryClient.invalidateQueries({ queryKey: keys.messages(owner, chatId) })
      const normalizedTitle = activeChat.title.trim().toLowerCase()
      if (normalizedTitle === 'untitled notebook' || normalizedTitle === 'new chat') {
        await queryClient.invalidateQueries({ queryKey: keys.chats(owner) })
      }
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

  function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void sendQuestion(draft)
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
    setUploadStatus(`Uploading ${file.name}…`)
    setNotice('')
    try {
      const queued = await mutations.upload.mutateAsync({ chat: activeChat.chat_id, file })
      if (currentView.current.owner !== owner) return
      setUploadStatus(`Indexing ${queued.filename}…`)
      setJob({ id: queued.job_id, chat: activeChat.chat_id, filename: queued.filename })
      if (window.matchMedia('(max-width: 960px)').matches) {
        setMobileSidebarOpen(true)
      } else {
        setSidebarCollapsed(false)
      }
    } catch (error) {
      setUploadStatus('')
      setUploading('')
      handleRequestError(error)
    } finally {
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  function logout() {
    navigate('/login', { replace: true })
    cancelAnswer()
    setJob(null)
    setUploading('')
    setUploadStatus('')
    queryClient.clear()
    clearSession()
    setUser(null)
    setPending([])
    setNotice('')
    setAuthMessage('')
    setMobileSidebarOpen(false)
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
    return (
      <main className="state-screen" role="status">
        <BrandMark />
        <span>Opening People Notebook…</span>
      </main>
    )
  }

  if (!user) {
    if (!isAuthRoute) {
      return (
        <Navigate
          to="/login"
          replace
          state={{ from: location.pathname + location.search }}
        />
      )
    }
    const authView = (
      <AuthScreen
        mode={isSignupRoute ? 'signup' : 'login'}
        busy={authBusy}
        googleEnabled={Boolean(googleClientId)}
        message={authMessage}
        onEmailSubmit={signInWithEmail}
        onGoogleCredential={signInWithGoogle}
      />
    )
    return googleClientId ? (
      <GoogleOAuthProvider clientId={googleClientId}>{authView}</GoogleOAuthProvider>
    ) : (
      authView
    )
  }

  if (isAuthRoute) {
    return <Navigate to="/" replace />
  }

  if (location.pathname !== '/' && (!notebookRoute || !validTab)) {
    return (
      <main className="state-screen">
        <h1>Page not found</h1>
        <p>The page you requested does not exist.</p>
        <button type="button" className="btn-primary" onClick={() => navigate('/')}>
          Back to notebooks
        </button>
      </main>
    )
  }

  if (routeChatId && workspace.chats.isPending) {
    return (
      <main className="state-screen" role="status">
        <BrandMark />
        <span>Opening notebook…</span>
      </main>
    )
  }

  if (routeChatId && !activeChat) {
    return (
      <main className="state-screen">
        <h1>{workspace.chats.error ? 'Unable to load notebook' : 'Notebook not found'}</h1>
        <p>
          {workspace.chats.error
            ? errorMessage(workspace.chats.error)
            : 'This notebook is unavailable to your account.'}
        </p>
        <button type="button" className="btn-primary" onClick={() => navigate('/')}>
          All notebooks
        </button>
      </main>
    )
  }

  const deleteModal = deleteTarget && (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={() => {
        if (!deleting) setDeleteTarget(null)
      }}
    >
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-nb-title"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="delete-nb-title">Delete notebook?</h2>
        <p>
          <strong>{deleteTarget.title}</strong> and its conversation history and uploaded PDFs will
          be permanently deleted.
        </p>
        <div className="modal-actions">
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setDeleteTarget(null)}
            disabled={deleting}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn-danger"
            onClick={() => void confirmDeleteNotebook()}
            disabled={deleting}
          >
            {deleting ? 'Deleting…' : 'Delete notebook'}
          </button>
        </div>
      </div>
    </div>
  )

  if (!activeChat) {
    return (
      <>
        <HomeView
          user={user}
          chats={visibleChats}
          search={notebookSearch}
          theme={theme}
          notice={notice}
          creating={mutations.create.isPending}
          onSearchChange={setNotebookSearch}
          onCreateNotebook={() => void createNotebook()}
          onOpenNotebook={openNotebook}
          onRenameNotebook={(chat, title) => void renameNotebook(chat.chat_id, title)}
          onDeleteNotebook={(chat) => setDeleteTarget(chat)}
          onToggleTheme={toggleTheme}
          onLogout={logout}
          onDismissNotice={() => setNotice('')}
        />
        {deleteModal}
      </>
    )
  }

  return (
    <div className="workspace-shell">
      <Sidebar
        user={user}
        chats={chats}
        activeChatId={activeChat.chat_id}
        documents={documents}
        uploading={uploading}
        uploadStatus={uploadStatus}
        theme={theme}
        mobileOpen={mobileSidebarOpen}
        collapsed={sidebarCollapsed}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onToggleCollapse={() => setSidebarCollapsed((value) => !value)}
        onHome={returnHome}
        onCreateNotebook={() => void createNotebook()}
        onOpenNotebook={openNotebook}
        onRenameNotebook={(chat, title) => void renameNotebook(chat.chat_id, title)}
        onDeleteNotebook={(chat) => setDeleteTarget(chat)}
        onUploadClick={chooseFile}
        onToggleTheme={toggleTheme}
        onLogout={logout}
      />

      <div className="workspace-main">
        <header className="workspace-header">
          <div className="ws-header-left">
            <button
              type="button"
              className="icon-btn mobile-only"
              onClick={() => setMobileSidebarOpen(true)}
              aria-label="Open sidebar and sources"
            >
              <Icon name="menu" size={19} />
            </button>

            {renaming ? (
              <form className="rename-form" onSubmit={submitRename}>
                <input
                  aria-label="Notebook title"
                  value={titleDraft}
                  maxLength={200}
                  onChange={(event) => setTitleDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Escape') {
                      setTitleDraft(activeChat.title)
                      setRenaming(false)
                    }
                  }}
                  autoFocus
                />
                <button type="submit" className="icon-btn" aria-label="Save notebook title">
                  <Icon name="check" size={16} />
                </button>
              </form>
            ) : (
              <div className="title-menu-wrap" ref={titleMenuRef}>
                <button
                  type="button"
                  className="title-dropdown-btn"
                  aria-expanded={titleMenuOpen}
                  aria-controls="notebook-title-menu"
                  onClick={() => setTitleMenuOpen((open) => !open)}
                  title={activeChat.title}
                >
                  <span>{activeChat.title}</span>
                  <Icon name="chevronDown" size={16} />
                </button>
                {titleMenuOpen && (
                  <div id="notebook-title-menu" className="popover-menu" role="menu">
                    <button
                      type="button"
                      className="popover-menu-item"
                      role="menuitem"
                      onClick={() => {
                        setTitleMenuOpen(false)
                        setRenaming(true)
                      }}
                    >
                      <Icon name="edit" size={15} />
                      <span>Rename notebook</span>
                    </button>
                    <button
                      type="button"
                      className="popover-menu-item"
                      role="menuitem"
                      onClick={() => {
                        setTitleMenuOpen(false)
                        setTab(tab === 'studio' ? 'chat' : 'studio')
                      }}
                    >
                      <Icon name={tab === 'studio' ? 'chat' : 'spark'} size={15} />
                      <span>{tab === 'studio' ? 'Switch to Chat' : 'Open Studio'}</span>
                    </button>
                    <div className="popover-divider" />
                    <button
                      type="button"
                      className="popover-menu-item danger"
                      role="menuitem"
                      onClick={() => {
                        setTitleMenuOpen(false)
                        setDeleteTarget(activeChat)
                      }}
                    >
                      <Icon name="trash" size={15} />
                      <span>Delete notebook</span>
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="ws-header-right">
            <button
              type="button"
              className="ghost-btn"
              onClick={() => setTab(tab === 'studio' ? 'chat' : 'studio')}
            >
              <Icon name={tab === 'studio' ? 'chat' : 'spark'} size={15} />
              <span className="hide-sm">{tab === 'studio' ? 'Chat' : 'Studio'}</span>
            </button>
          </div>
        </header>

        {notice && (
          <div className="ws-notice" role="status">
            <Icon name="alert" size={16} />
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice('')} aria-label="Dismiss notice">
              <Icon name="x" size={15} />
            </button>
          </div>
        )}

        {tab === 'studio' ? (
          <StudioView onBackToChat={() => setTab('chat')} />
        ) : (
          <ChatPane
            title={activeChat.title}
            documents={documents}
            messages={messages}
            draft={draft}
            answering={answering}
            streamStatus={streamStatus}
            strategies={strategies}
            onStrategiesChange={setStrategies}
            loadingMessages={workspace.messages.isLoading}
            onDraftChange={setDraft}
            onSubmit={submitQuestion}
            onQuickAsk={(question) => void sendQuestion(question)}
            onCancelAnswer={() => {
              cancelAnswer()
              setNotice('Stopped receiving. The server may still save the answer; reopen this notebook to refresh history.')
            }}
            onAddSource={chooseFile}
            onDropPdf={(file) => void uploadPdf(file)}
            messageList={messageList}
          />
        )}
      </div>

      <input
        ref={fileInput}
        className="hidden-input"
        type="file"
        accept="application/pdf,.pdf"
        onChange={(event) => void uploadPdf(event.target.files?.[0])}
      />
      {deleteModal}
    </div>
  )
}

function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message
  return 'Something went wrong. Please try again.'
}

export default App

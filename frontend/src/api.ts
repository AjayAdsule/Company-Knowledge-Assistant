import type {
  Chat,
  ChatAnswer,
  ChatDocument,
  ChatMessage,
  JobStatus,
  QueuedDocument,
  TokenResponse,
  User,
} from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const SESSION_KEY = 'people-notebook.session'

type StoredSession = {
  accessToken: string
  expiresAt: number
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

function readSession(): StoredSession | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY)
    if (!raw) return null
    const session = JSON.parse(raw) as StoredSession
    if (!session.accessToken || session.expiresAt <= Date.now()) {
      localStorage.removeItem(SESSION_KEY)
      return null
    }
    return session
  } catch {
    localStorage.removeItem(SESSION_KEY)
    return null
  }
}

export function getAccessToken(): string | null {
  return readSession()?.accessToken ?? null
}

export function saveAccessToken(token: TokenResponse): void {
  const session: StoredSession = {
    accessToken: token.access_token,
    expiresAt: Date.now() + token.expires_in * 1000,
  }
  localStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function clearSession(): void {
  localStorage.removeItem(SESSION_KEY)
}

async function request<T>(path: string, init: RequestInit = {}, authenticated = true): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const token = authenticated ? getAccessToken() : null
  if (authenticated && token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError('The API could not be reached. Check that the backend is running.', 0)
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}).`
    try {
      const body = (await response.json()) as { detail?: string | Array<{ msg?: string }> }
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((item) => item.msg).filter(Boolean).join(' ')
    } catch {
      // Keep the status-based message when the server returned no JSON detail.
    }
    if (response.status === 401) clearSession()
    throw new ApiError(message, response.status)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  register: (email: string, password: string) =>
    request<User>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }, false),

  login: (email: string, password: string) =>
    request<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }, false),

  googleLogin: (idToken: string) =>
    request<TokenResponse>('/auth/google', {
      method: 'POST',
      body: JSON.stringify({ id_token: idToken }),
    }, false),

  me: () => request<User>('/auth/me'),

  chats: () => request<Chat[]>('/chats'),

  createChat: (title: string) =>
    request<Chat>('/chats', { method: 'POST', body: JSON.stringify({ title }) }),

  renameChat: (chatId: string, title: string) =>
    request<Chat>(`/chats/${chatId}`, { method: 'PATCH', body: JSON.stringify({ title }) }),

  deleteChat: (chatId: string) =>
    request<void>(`/chats/${chatId}`, { method: 'DELETE' }),

  documents: (chatId: string) =>
    request<ChatDocument[]>(`/chats/${chatId}/documents`),

  messages: (chatId: string) => request<ChatMessage[]>(`/chats/${chatId}/messages?limit=100`),

  answer: (chatId: string, question: string) =>
    request<ChatAnswer>(`/documents/${chatId}/answer`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),

  upload: (chatId: string, file: File) => {
    const body = new FormData()
    body.append('chat_id', chatId)
    body.append('file', file)
    return request<QueuedDocument>('/upload-document', { method: 'POST', body })
  },

  job: (jobId: string) => request<JobStatus>(`/jobs/${jobId}`),
}

export const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID ?? ''

/** Read NDJSON across arbitrary UTF-8/network chunk boundaries. */
export async function streamAnswer(
  chatId: string,
  body: import('./types').AnswerRequest,
  signal: AbortSignal,
  onProgress: (text: string, status: string) => void,
): Promise<ChatAnswer> {
  const response = await fetch(`${API_BASE_URL}/documents/${chatId}/answer/stream`, {
    method: 'POST', signal,
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${getAccessToken() ?? ''}` },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    if (response.status === 401) clearSession()
    throw new ApiError(`Answer request failed (${response.status}).`, response.status)
  }
  if (!response.body) throw new Error('Streaming is unavailable.')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let text = ''
  let completed: ChatAnswer | undefined
  function consume(line: string) {
    if (!line.trim()) return
    const event = JSON.parse(line)
    if (event.type === 'error') throw new ApiError(event.message || 'Answer failed.', event.status || 500)
    if (event.type === 'status' && typeof event.message === 'string') onProgress(text, event.message)
    else if (event.type === 'preview' && typeof event.text === 'string') {
      text = event.text
      onProgress(text, 'Generating · not yet validated')
    } else if (event.type === 'complete') {
      const result = event.result as ChatAnswer
      if (result?.chat_id !== chatId || typeof result.answer !== 'string' || !Array.isArray(result.citations) || !Array.isArray(result.chunks) || result.citations.some(c => typeof c.source !== 'string' || !Number.isInteger(c.page) || c.page < 1)) {
        throw new Error('The server returned an invalid answer payload.')
      }
      completed = result
    }
  }
  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      let newline: number
      while ((newline = buffer.indexOf('\n')) >= 0) {
        consume(buffer.slice(0, newline))
        buffer = buffer.slice(newline + 1)
      }
      if (done) break
    }
    consume(buffer)
    if (!completed) throw new Error('The answer stream ended early. Refresh history before sending again.')
    return completed
  } finally {
    await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}

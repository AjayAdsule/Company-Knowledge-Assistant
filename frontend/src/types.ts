export type User = {
  id: string
  email: string
}

export type TokenResponse = {
  access_token: string
  token_type: 'bearer'
  expires_in: number
}

export type Chat = {
  chat_id: string
  title: string
  created_at: string
}

export type ChatDocument = {
  document_id: string
  filename: string
  content_type: string
}

export type Citation = {
  source: string
  page: number
}

export type ChatMessage = {
  id: string
  chat_id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
  citations?: Citation[]
  chunks?: FusedChunk[]
}

export type QueuedDocument = {
  filename: string
  content_type: 'application/pdf'
  size_bytes: number
  status: 'queued'
  document_id: string
  job_id: string
}

export type JobStatus = {
  job_id: string
  document_id: string
  status: 'waiting' | 'running' | 'completed' | 'failed'
}

export type FusedChunk = {
  chunk_id: string
  text: string
  source: string
  page: number
  score: number
  rrf_score: number
  matched_strategies: string[]
}

export type SearchStrategies = {
  include_rewrite: boolean
  include_step_back: boolean
  include_subquestions: boolean
  include_hyde: boolean
}

export type AnswerRequest = { question: string } & Partial<SearchStrategies>

export type ChatAnswer = {
  chat_id: string
  answer: string
  citations: Citation[]
  chunks: FusedChunk[]
}

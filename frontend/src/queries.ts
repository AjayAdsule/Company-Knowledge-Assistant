import { QueryClient, useMutation, useQuery } from '@tanstack/react-query'
import { api, streamAnswer } from './api'
import type { SearchStrategies } from './types'

export const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 30_000, refetchOnWindowFocus: false }, mutations: { retry: false } },
})

export const keys = {
  chats: (owner: string) => [owner, 'chats'] as const,
  documents: (owner: string, chat: string) => [owner, 'documents', chat] as const,
  messages: (owner: string, chat: string) => [owner, 'messages', chat] as const,
}

export function useWorkspace(owner: string, chat: string) {
  const chats = useQuery({ queryKey: keys.chats(owner), queryFn: api.chats, enabled: !!owner })
  const documents = useQuery({ queryKey: keys.documents(owner, chat), queryFn: () => api.documents(chat), enabled: !!owner && !!chat })
  const messages = useQuery({ queryKey: keys.messages(owner, chat), queryFn: () => api.messages(chat), enabled: !!owner && !!chat })
  return { chats, documents, messages }
}

export function useWorkspaceMutations() {
  const create = useMutation({ mutationFn: api.createChat })
  const rename = useMutation({ mutationFn: ({ chat, title }: { chat: string; title: string }) => api.renameChat(chat, title) })
  const remove = useMutation({ mutationFn: (chat: string) => api.deleteChat(chat) })
  const upload = useMutation({ mutationFn: ({ chat, file }: { chat: string; file: File }) => api.upload(chat, file) })
  const answer = useMutation({ mutationFn: ({ chat, question, strategies, signal, progress }: {
    chat: string; question: string; strategies: SearchStrategies; signal: AbortSignal; progress: (text: string, status: string) => void
  }) => streamAnswer(chat, { question, ...strategies }, signal, progress) })
  return { create, rename, remove, upload, answer }
}

export function useIndexingJob(owner: string, job: string) {
  return useQuery({
    queryKey: [owner, 'job', job], queryFn: () => api.job(job), enabled: !!owner && !!job,
    refetchInterval: query => ['completed', 'failed'].includes(query.state.data?.status ?? '') || query.state.error ? false : 1500,
  })
}

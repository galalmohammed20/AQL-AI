export type ChatRole = 'user' | 'assistant'

export type RagStatus = 'cited' | 'no_references' | 'insufficient_context'

export interface Citation {
  label: string
  document_id: string
  chunk_id: string
  source: string
  start: number
  end: number
}

export interface RagMetadata {
  rag_status: RagStatus
  citations: Citation[]
}

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  rag?: RagMetadata
}

export interface ChatRequest {
  message: string
  conversation_id: string | null

  mode: 'local' | 'auto' | 'cloud'
  allow_cloud: boolean
  use_memory: boolean
  use_rag: boolean
  data_classification: 'unknown' | 'public'
}

export interface ChatResponse {
  conversation_id: string
  reply: string
  provider?: string
  model?: string
  location?: 'local' | 'cloud'
  rag?: RagMetadata
}

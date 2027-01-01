import { ApiClient } from './client.ts'

import type {
  ChatRequest,
  ChatResponse,
} from '../features/chat/types'

function isChatResponse(
  data: unknown,
): data is ChatResponse {
  return (
    typeof data === 'object' &&
    data !== null &&
    'conversation_id' in data &&
    typeof data.conversation_id === 'string' &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
      .test(data.conversation_id) &&
    'reply' in data &&
    typeof data.reply === 'string' &&
    data.reply.trim().length > 0
  )
}

export async function sendChat(
  apiKey: string,
  message: string,
  conversationId: string | null,
): Promise<ChatResponse> {
  const client = new ApiClient(apiKey)

  const payload: ChatRequest = {
    message,
    conversation_id: conversationId,
    mode: 'local',
    allow_cloud: false,
    use_memory: false,
    use_rag: false,
    data_classification: 'unknown',
  }

  const response = await client.request(
    '/api/v1/chat',
    AbortSignal.timeout(120000),
    payload,
  )

  const data: unknown = await response.json()

  if (!isChatResponse(data)) {
    throw new Error('Invalid chat response')
  }

  if (
    conversationId !== null &&
    data.conversation_id !== conversationId
  ) {
    throw new Error('Conversation mismatch')
  }

  return data
}


/** Explicitly public single-turn cloud request. Never forwards history, memory or RAG. */
export async function sendCloudChat(
  apiKey: string, message: string, confirmed: boolean, signal: AbortSignal,
): Promise<ChatResponse> {
  if (!apiKey.trim() || confirmed !== true || typeof message !== 'string' ||
      !message.trim() || Array.from(message).length > 4000) throw Error('Unconfirmed or invalid cloud request')
  const payload: ChatRequest = {
    message, conversation_id: null, mode: 'cloud', allow_cloud: true,
    use_memory: false, use_rag: false, data_classification: 'public',
  }
  const response = await new ApiClient(apiKey).request('/api/v1/chat', signal, payload)
  if (response.headers.get('x-aql-location') !== 'cloud') {
    await response.body?.cancel().catch(() => {})
    throw Error('Unexpected cloud response location')
  }
  const data: unknown = await response.json()
  if (!isChatResponse(data) || data.reply.length > 65536 ||
      'citations' in data || 'rag_status' in data) throw Error('Invalid cloud response')
  return {conversation_id:data.conversation_id,reply:data.reply,location:'cloud',
    provider:response.headers.get('x-aql-provider')?.slice(0,80),
    model:response.headers.get('x-aql-model')?.slice(0,80)}
}

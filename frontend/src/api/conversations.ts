import { parseRagMetadata } from './citations.ts'
import { ApiClient } from './client.ts'

import type {
  ChatMessage,
} from '../features/chat/types'

export interface Conversation {
  conversation_id: string
  messages: ChatMessage[]
}

export function validConversationId(id: string) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
    .test(id)
}

async function parseConversation(
  response: Response,
): Promise<Conversation> {
  const data: unknown = await response.json()

  if (
    typeof data !== 'object' ||
    data === null ||
    !('conversation_id' in data) ||
    typeof data.conversation_id !== 'string' ||
    !validConversationId(data.conversation_id) ||
    !('messages' in data) ||
    !Array.isArray(data.messages)
  ) {
    throw new Error('Invalid conversation')
  }

  const messages: ChatMessage[] = []

  for (const item of data.messages) {
    if (
      typeof item !== 'object' ||
      item === null ||
      typeof item.content !== 'string'
    ) {
      throw new Error('Invalid history message')
    }

    if (item.role === 'system') continue

    if (
      item.role !== 'user' &&
      item.role !== 'assistant'
    ) {
      throw new Error('Invalid history role')
    }

    const hasRag = item.rag_status != null || item.citations != null
    if (hasRag && item.role !== 'assistant') throw Error('Unexpected RAG metadata')
    const rag = hasRag ? parseRagMetadata(item, item.content) : undefined
    messages.push({
      id: crypto.randomUUID(),
      role: item.role,
      content: item.content,
      ...(rag ? {rag} : {}),
    })
  }

  return {
    conversation_id: data.conversation_id,
    messages,
  }
}

export async function createConversation(
  apiKey: string,
  signal: AbortSignal,
): Promise<Conversation> {
  const response = await new ApiClient(apiKey).request(
    '/api/v1/conversations',
    signal,
    {},
  )

  const conversation = await parseConversation(response)

  if (conversation.messages.length !== 0) {
    throw new Error('Expected empty conversation')
  }

  return conversation
}

export async function getConversation(
  apiKey: string,
  id: string,
  markOpened = false,
): Promise<Conversation> {
  const identifier = id.trim().toLowerCase()

  if (!validConversationId(identifier)) {
    throw new Error('Invalid conversation ID')
  }

  const response = await new ApiClient(apiKey).request(
    `/api/v1/conversations/${identifier}${markOpened ? "/open" : ""}`,
    AbortSignal.timeout(10000),
    markOpened ? {} : undefined,
  )

  const conversation = await parseConversation(response)

  if (conversation.conversation_id !== identifier) {
    throw new Error('Conversation mismatch')
  }

  return conversation
}

import { ApiClient } from './client.ts'
import { validConversationId } from './conversations.ts'

export interface ConversationSummary {
  conversation_id: string
  title: string
  pinned: boolean
  created_at: string
  updated_at: string
}

export interface ConversationList {
  items: ConversationSummary[]
  has_more: boolean
  last_conversation_id: string | null
}

function summary(value: unknown): ConversationSummary {
  if (typeof value !== 'object' || value === null) throw Error('Invalid conversation summary')
  const row = value as Record<string, unknown>
  if (typeof row.conversation_id !== 'string' || !validConversationId(row.conversation_id) ||
      typeof row.title !== 'string' || !row.title.trim() || Array.from(row.title).length > 120 ||
      typeof row.pinned !== 'boolean' || typeof row.created_at !== 'string' ||
      typeof row.updated_at !== 'string' || !Number.isFinite(Date.parse(row.created_at)) ||
      !Number.isFinite(Date.parse(row.updated_at))) throw Error('Invalid conversation summary')
  return {conversation_id: row.conversation_id, title: row.title, pinned: row.pinned,
    created_at: row.created_at, updated_at: row.updated_at}
}

function pathFor(id: string): `/api/v1/${string}` {
  if (!validConversationId(id)) throw Error('Invalid conversation ID')
  return `/api/v1/conversations/${id.toLowerCase()}`
}

export async function listConversations(key: string, query = '', offset = 0, signal?: AbortSignal): Promise<ConversationList> {
  if (Array.from(query).length > 160 || !Number.isInteger(offset) || offset < 0 || offset > 100000) throw Error('Invalid search')
  const params = new URLSearchParams({offset: String(offset), limit: '50'})
  const response = await new ApiClient(key).request(
    query ? '/api/v1/conversations/search' : `/api/v1/conversations?${params}`,
    signal ?? AbortSignal.timeout(10000),
    query ? {query, offset, limit: 50} : undefined,
  )
  const data: unknown = await response.json()
  if (typeof data !== 'object' || data === null || !('items' in data) || !Array.isArray(data.items) ||
      data.items.length > 50 || !('has_more' in data) || typeof data.has_more !== 'boolean' ||
      !('last_conversation_id' in data) ||
      (data.last_conversation_id !== null && (typeof data.last_conversation_id !== 'string' || !validConversationId(data.last_conversation_id)))) {
    throw Error('Invalid conversation list')
  }
  const items = data.items.map(summary)
  if (new Set(items.map(row => row.conversation_id)).size !== items.length || (data.has_more && items.length !== 50)) throw Error('Invalid conversation list')
  return { items, has_more: data.has_more, last_conversation_id: data.last_conversation_id }
}

export async function updateConversation(key: string, id: string, payload: {title?: string; pinned?: boolean}) {
  const response = await new ApiClient(key).request(pathFor(id), AbortSignal.timeout(10000), payload, 'application/json', 'PATCH')
  const row = summary(await response.json())
  if (row.conversation_id !== id.toLowerCase()) throw Error('Conversation mismatch')
  return row
}

export async function deleteConversation(key: string, id: string) {
  const response = await new ApiClient(key).request(pathFor(id), AbortSignal.timeout(10000), {confirmed: true}, 'application/json', 'DELETE')
  const data: unknown = await response.json()
  if (typeof data !== 'object' || data === null || !('deleted' in data) || data.deleted !== true) throw Error('Invalid deletion result')
}

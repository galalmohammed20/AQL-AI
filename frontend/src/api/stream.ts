import { parseRagMetadata } from './citations.ts'
import type { RagMetadata } from '../features/chat/types'
import { ApiClient } from './client.ts'

import type {
  ChatRequest,
  ChatResponse,
} from '../features/chat/types'

export class StreamError extends Error {
  readonly code: string
  constructor(code: unknown) {
    super('Backend streaming error')
    this.name = 'StreamError'
    const allowed = ['security_output_blocked', 'conversation_conflict', 'circuit_open', 'stream_timeout', 'stream_failed', 'invalid_citations']
    this.code = typeof code === 'string' && allowed.includes(code) ? code : 'stream_failed'
  }
}
const MAX_STREAM_CHARS = 1_048_576

export async function streamChat(
  apiKey: string,
  message: string,
  conversationId: string,
  signal: AbortSignal,
  onText: (text: string) => void,
  useRag = false,
  useMemory = false,
  mode: 'local' | 'auto' = 'local',
): Promise<ChatResponse> {

  if (typeof useRag !== 'boolean' || typeof useMemory !== 'boolean' || (useRag && useMemory)) throw Error('Conflicting context modes')
  if (mode !== 'local' && mode !== 'auto') throw Error('Invalid streaming mode')
  const payload: ChatRequest = {
    message,
    conversation_id: conversationId,
    mode: useRag || useMemory ? 'local' : mode,
    allow_cloud: false,
    use_memory: useMemory,
    use_rag: useRag,
    data_classification: 'unknown',
  }

  const response = await new ApiClient(apiKey).request(
    '/api/v1/chat/stream',
    signal,
    payload,
    'text/event-stream',
  )

  const location = response.headers.get('x-aql-location')
  if (location !== null && location !== 'local') {
    await response.body?.cancel().catch(() => {})
    throw Error('Unexpected streaming location')
  }
  if (!response.body) {
    throw new Error('Missing streaming body')
  }

  const reader = response.body.getReader()

  const decoder = new TextDecoder(
    'utf-8',
    { fatal: true },
  )

  let buffer = ''
  let reply = ''
  let event = ''
  let dataLines: string[] = []
  let received = 0
  let rag: RagMetadata | undefined

  try {
    while (true) {
      const chunk = await reader.read()

      if (chunk.done) { decoder.decode(); break }

      const text = decoder.decode(
        chunk.value,
        { stream: true },
      )

      received += text.length

      if (received > MAX_STREAM_CHARS) {
        throw new Error('Stream exceeds limit')
      }

      buffer += text

      let newline: number

      while ((newline = buffer.indexOf('\n')) !== -1) {
        const line = buffer
          .slice(0, newline)
          .replace(/\r$/, '')

        buffer = buffer.slice(newline + 1)

        if (line === '') {
          const name = event
          const raw = dataLines.join('\n')

          event = ''
          dataLines = []

          if (!raw) continue

          const parsed: unknown = JSON.parse(raw)

          if (
            typeof parsed !== 'object' ||
            parsed === null
          ) {
            throw new Error('Invalid SSE data')
          }

          if (Array.isArray(parsed)) throw new Error('Invalid SSE data')
          const data = parsed as Record<string, unknown>

          if (name === 'error') {
            throw new StreamError(data.code)
          }

          if (name === 'delta') {
            if (typeof data.text !== 'string' || rag !== undefined ||
                (useRag ? data.provisional !== true : data.provisional === true)) {
              throw new Error('Invalid delta')
            }

            reply += data.text

            // RAG chunks are provisional. Display only after citations and done.
            if (!useRag) onText(reply)

          } else if (name === 'citations') {
            if (!useRag || rag || !reply.trim()) throw Error('Unexpected citations')
            rag = parseRagMetadata(data, reply)
          } else if (name === 'done') {
            if (
              data.conversation_id !== conversationId ||
              !reply.trim() || (useRag && !rag)
            ) {
              throw new Error('Invalid completion event')
            }

            return {
              conversation_id: conversationId,
              reply,
              provider: response.headers.get('x-aql-provider')?.slice(0, 80),
              model: response.headers.get('x-aql-model')?.slice(0, 80),
              ...(location === 'local' ? {location: 'local' as const} : {}),
              ...(rag ? {rag} : {}),
            }
          } else {
            throw new Error('Unexpected SSE event')
          }

          continue
        }

        if (line.startsWith(':')) continue

        if (line.startsWith('event:')) {
          event = line.slice(6).trim()
        }

        if (line.startsWith('data:')) {
          dataLines.push(
            line.slice(5).replace(/^ /, ''),
          )
        }
      }
    }

    throw new Error('Stream ended without done event')

  } finally {
    try {
      await reader.cancel()
    } catch {
      // The stream may already be closed or aborted.
    }

    reader.releaseLock()
  }
}

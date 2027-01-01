import { useRef, useState } from 'react'

import { sendCloudChat } from '../../api/chat'
import { ApiError } from '../../api/client'
import { streamChat, StreamError } from '../../api/stream'

import {
  createConversation,
  getConversation,
  validConversationId,
} from '../../api/conversations'

import type { ChatMessage, ChatResponse } from './types'

export type ChatFailure =
  | 'missing_key'
  | 'invalid_message'
  | 'unauthorized'
  | 'rate_limit'
  | 'unavailable'
  | 'conflict'
  | 'timeout'
  | 'failed'
  | 'cancelled'
  | 'invalid_id'
  | 'not_found'
  | 'sync_required'
  | 'blocked'
  | 'invalid_citations'
  | 'cloud_uncertain'
  | 'cloud_unavailable'

function classifyError(failure: unknown): ChatFailure {
  if (failure instanceof StreamError) {
    if (failure.code === 'conversation_conflict') return 'conflict'
    if (failure.code === 'stream_timeout') return 'timeout'
    if (failure.code === 'circuit_open') return 'unavailable'
    if (failure.code === 'invalid_citations') return 'invalid_citations'
    if (failure.code === 'security_output_blocked') return 'blocked'
  }
  if (failure instanceof ApiError) {
    switch (failure.status) {
      case 401:
      case 403:
        return 'unauthorized'
      case 404:
        return 'not_found'
      case 409:
        return 'conflict'
      case 422:
        return 'invalid_message'
      case 429:
        return 'rate_limit'
      case 502:
      case 503:
        return 'unavailable'
    }
  }

  if (
    failure instanceof Error &&
    failure.name === 'TimeoutError'
  ) {
    return 'timeout'
  }

  return 'failed'
}

export function useChat(apiKey: string, cloudAvailable = false) {
  const [messages, setMessages] =
    useState<ChatMessage[]>([])

  const [conversationId, setConversationId] =
    useState<string | null>(null)

  const [provider, setProvider] = useState<string | null>(null)
  const [model, setModel] = useState<string | null>(null)
  const [location, setLocation] = useState<'local' | 'cloud' | null>(null)
  const [routeMode, setRoute] = useState<'local' | 'auto' | 'cloud'>('local')
  const canCloud = cloudAvailable && conversationId === null && messages.length === 0
  function setRouteMode(mode: 'local' | 'auto' | 'cloud') {
    if (locked.current || (mode === 'cloud' && (!canCloud || useRag || useMemory))) return
    setRoute(mode)
  }
  const [draft, setDraft] = useState('')
  const [contextMode, setContextMode] = useState<'none' | 'rag' | 'memory'>('none')
  const useRag = contextMode === 'rag'
  const useMemory = contextMode === 'memory'
  function setUseRag(enabled: boolean) { if (!locked.current) { if (enabled) setRoute('local'); setContextMode(previous => enabled ? 'rag' : previous === 'rag' ? 'none' : previous) } }
  function setUseMemory(enabled: boolean) { if (!locked.current) { if (enabled) setRoute('local'); setContextMode(previous => enabled ? 'memory' : previous === 'memory' ? 'none' : previous) } }
  const [partial, setPartial] = useState('')
  const [pending, setPending] = useState('')
  const [busy, setBusy] = useState(false)
  const [needsSync, setNeedsSync] = useState(false)

  const [error, setError] =
    useState<ChatFailure | null>(null)

  const locked = useRef(false)
  const uncertain = useRef<{ id: string; content: string; count: number } | null>(null)

  const controllerRef =
    useRef<AbortController | null>(null)

  const [stopping, setStopping] = useState(false)

  async function send(confirmedCloud = false) {
    if (locked.current) return

    if (needsSync) {
      setError('sync_required')
      return
    }

    if (!apiKey.trim()) {
      setError('missing_key')
      return
    }

    const content = draft.trim()

    if (!content || Array.from(content).length > (useRag ? 2000 : 4000)) {
      setError('invalid_message')
      return
    }

    const cloud = routeMode === 'cloud'
    if (cloud && (!canCloud || useRag || useMemory || confirmedCloud !== true)) {
      setError('cloud_unavailable')
      return
    }

    locked.current = true

    const controller = new AbortController()

    controllerRef.current = controller

    const signal = AbortSignal.any([
      controller.signal,
      AbortSignal.timeout(120000),
    ])

    setBusy(true)
    setPartial('')
    setPending(content)
    setError(null)

    let streamStarted = false
    let cloudStarted = false

    try {
      let identifier = conversationId
      let response: ChatResponse
      if (cloud) {
        cloudStarted = true
        response = await sendCloudChat(apiKey, content, confirmedCloud, signal)
      } else {

      if (!identifier) {
        const created = await createConversation(
          apiKey,
          signal,
        )

        identifier = created.conversation_id

        setConversationId(identifier)
      }

      signal.throwIfAborted()

      streamStarted = true
      uncertain.current = { id: identifier, content, count: messages.length }

      response = await streamChat(
        apiKey,
        content,
        identifier,
        signal,
        setPartial,
        useRag,
        useMemory,
        routeMode === 'auto' ? 'auto' : 'local',
      )
      }

      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: 'user',
          content,
        },
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: response.reply,
          ...(response.rag ? {rag: response.rag} : {}),
        },
      ])

      setConversationId(response.conversation_id)
      setProvider(response.provider ?? null)
      setModel(response.model ?? null)
      setLocation(response.location ?? null)
      setDraft('')
      setNeedsSync(false)
      uncertain.current = null

    } catch (failure) {
      if (cloudStarted && !(failure instanceof ApiError && [401,429].includes(failure.status))) {
        setNeedsSync(true)
        setError('cloud_uncertain')
      } else {
      if (streamStarted && !(failure instanceof ApiError && [401, 403, 422, 429].includes(failure.status))) {
        setNeedsSync(true)
      }

      setError(
        controller.signal.aborted
          ? 'cancelled'
          : classifyError(failure),
      )
      }

    } finally {
      if (cloud) setRoute('local')
      controllerRef.current = null
      locked.current = false

      setPartial('')
      setPending('')
      setStopping(false)
      setBusy(false)
    }
  }

  function stop() {
    if (!controllerRef.current) return

    setStopping(true)

    controllerRef.current.abort()
  }

  async function restore(id: string, markOpened = false) {
    if (locked.current) return

    if (!apiKey.trim()) {
      setError('missing_key')
      return
    }

    const identifier = id.trim().toLowerCase()

    if (!validConversationId(identifier)) {
      setError('invalid_id')
      return
    }

    locked.current = true
    setBusy(true)
    setError(null)

    try {
      const restored = await getConversation(
        apiKey,
        identifier,
        markOpened,
      )

      setMessages(restored.messages)
      setProvider(null)
      setModel(null)
      setLocation(null)
      setRoute('local')
      setConversationId(restored.conversation_id)
      if (identifier !== conversationId) setContextMode('none')

      const submitted = uncertain.current
      const recovered = submitted?.id === identifier &&
        restored.messages.length > submitted.count &&
        restored.messages[submitted.count]?.role === 'user' &&
        restored.messages[submitted.count]?.content === submitted.content &&
        restored.messages[submitted.count + 1]?.role === 'assistant'
      if (identifier !== conversationId || (recovered && draft.trim() === submitted?.content)) {
        setDraft('')
      }
      uncertain.current = null

      setNeedsSync(false)

    } catch (failure) {
      setError(classifyError(failure))
    } finally {
      locked.current = false
      setBusy(false)
    }
  }

  function newChat() {
    if (locked.current) return

    setMessages([])
    setContextMode('none')
    setConversationId(null)
    setProvider(null)
    setModel(null)
    setLocation(null)
    setRoute('local')
    setDraft('')
    setPartial('')
    setPending('')
    setError(null)
    setNeedsSync(false)
    uncertain.current = null
  }

  return {
    messages,
    conversationId,
    provider,
    model,
    location,
    routeMode,
    canCloud: canCloud && !useRag && !useMemory,
    setRouteMode,
    draft,
    setDraft,
    useRag,
    setUseRag,
    useMemory,
    setUseMemory,
    partial,
    pending,
    busy,
    stopping,
    needsSync,
    error,
    send,
    stop,
    restore,
    newChat,
  }
}

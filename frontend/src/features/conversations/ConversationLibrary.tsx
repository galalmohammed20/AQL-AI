import { useEffect, useRef, useState } from 'react'
import { listConversations, updateConversation, deleteConversation, type ConversationSummary } from '../../api/catalog'
import { ApiError } from '../../api/client'
import type { Locale } from '../../i18n/translations'
import type { useChat } from '../chat/useChat'
import { directionForText } from '../chat/direction'

interface Props {
  locale: Locale
  apiKey: string
  chat: ReturnType<typeof useChat>
  onChat: () => void
  onSettings: () => void
}

function groupFor(row: ConversationSummary, locale: Locale) {
  if (row.pinned) return locale === 'ar' ? 'مثبتة' : 'Pinned'
  const day = new Date(row.updated_at)
  const today = new Date()
  if (day.toDateString() === today.toDateString()) return locale === 'ar' ? 'اليوم' : 'Today'
  today.setDate(today.getDate() - 1)
  if (day.toDateString() === today.toDateString()) return locale === 'ar' ? 'أمس' : 'Yesterday'
  return day.toLocaleDateString(locale, {year: 'numeric', month: 'long'})
}

export function ConversationLibrary({locale, apiKey, chat, onChat, onSettings}: Props) {
  const t = (en: string, ar: string) => locale === 'ar' ? ar : en
  const [items, setItems] = useState<ConversationSummary[]>([])
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(false)
  const [mutating, setMutating] = useState(false)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<{id: string; title: string} | null>(null)
  const [deleting, setDeleting] = useState<ConversationSummary | null>(null)
  const latest = useRef({chat, apiKey, onChat})
  useEffect(() => { latest.current = {chat, apiKey, onChat} }, [chat, apiKey, onChat])
  const count = chat.messages.length
  const busy = chat.busy
  const activeId = chat.conversationId
  const restored = useRef(false)

  useEffect(() => {
    restored.current = false
    setQuery('')
    setSearch('')
    setOffset(0)
    setItems([])
    setHasMore(false)
    setError('')
    setEditing(null)
    setDeleting(null)
  }, [apiKey])

  useEffect(() => {
    if (!apiKey || busy) return
    const controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10000)])
    setLoading(true)
    setError('')
    void listConversations(apiKey, query, offset, signal).then(data => {
      if (controller.signal.aborted) return
      setItems(data.items)
      setHasMore(data.has_more)
      if (!restored.current && !query && offset === 0) {
        restored.current = true
        const current = latest.current.chat
        if (data.last_conversation_id && !current.conversationId && !current.draft.trim() && !current.busy) {
          void current.restore(data.last_conversation_id, true)
        }
      }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) {
        setItems([])
        setHasMore(false)
        setError(failure instanceof ApiError && failure.status === 401 ? 'auth' : 'load')
      }
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [apiKey, query, offset, revision, count, busy, activeId])

  function refresh() { setRevision(value => value + 1) }

  function open(row: ConversationSummary) {
    if (busy || mutating || row.conversation_id === activeId) { if (row.conversation_id === activeId) onChat(); return }
    if (chat.draft.trim() && !window.confirm(t('Discard the current draft?', 'حذف المسودة الحالية؟'))) return
    onChat()
    void chat.restore(row.conversation_id, true)
  }

  async function change(id: string, payload: {title?: string; pinned?: boolean}) {
    if (mutating || busy) return
    setMutating(true)
    setError('')
    try {
      await updateConversation(apiKey, id, payload)
      if (latest.current.apiKey !== apiKey) return
      setEditing(null)
      setOffset(0)
      refresh()
    } catch { if (latest.current.apiKey === apiKey) setError('save') }
    finally { setMutating(false) }
  }

  async function remove() {
    if (!deleting || mutating || busy) return
    const id = deleting.conversation_id
    setMutating(true)
    setError('')
    try {
      await deleteConversation(apiKey, id)
      if (latest.current.apiKey !== apiKey) return
      if (latest.current.chat.conversationId === id && !latest.current.chat.busy) latest.current.chat.newChat()
      setDeleting(null)
      setOffset(0)
      refresh()
    } catch { if (latest.current.apiKey === apiKey) setError('delete') }
    finally { setMutating(false) }
  }

  const groups = new Map<string, ConversationSummary[]>()
  for (const row of items) {
    const label = groupFor(row, locale)
    const group = groups.get(label) ?? []
    group.push(row)
    groups.set(label, group)
  }

  return <section className="conversation-library" aria-label={t('Conversation library', 'سجل المحادثات')}>
    <div className="library-heading">
      <h2>{t('Conversations', 'المحادثات')}</h2>
      <button type="button" className="icon-control library-refresh" title={t('Refresh conversations', 'تحديث المحادثات')} aria-label={t('Refresh conversations', 'تحديث المحادثات')} disabled={!apiKey || loading || busy || mutating} onClick={refresh}>↻</button>
    </div>
    {!apiKey ? <button type="button" className="library-connect" onClick={onSettings}>{t('Verify API key to load history', 'تحقق من المفتاح لعرض السجل')}</button> : <>
      <form className="library-search" onSubmit={event => { event.preventDefault(); setOffset(0); setQuery(search.trim()); refresh() }}>
        <input className="field-input" aria-label={t('Search conversations', 'بحث المحادثات')} placeholder={t('Search…', 'بحث…')} value={search} maxLength={160} onChange={event => setSearch(event.target.value)} />
        <button type="submit" className="icon-control" aria-label={t('Search', 'بحث')} disabled={busy || mutating}>⌕</button>
      </form>
      {query && <button className="quiet-button" type="button" disabled={busy || mutating} onClick={() => { setSearch(''); setQuery(''); setOffset(0) }}>{t('Clear search', 'مسح البحث')}</button>}
      {error && <p className="library-error" role="alert">{error === 'auth' ? t('Verify your key again.', 'تحقق من المفتاح مجدداً.') : error === 'load' ? t('Could not load history.', 'تعذر تحميل السجل.') : t('Change failed. Refresh before retrying.', 'تعذر التعديل. حدّث السجل قبل المحاولة.')}</p>}
      {loading && <p className="library-status" role="status">{t('Loading conversations…', 'جارٍ تحميل المحادثات…')}</p>}
      {!loading && !error && items.length === 0 && <p className="library-status">{query ? t('No matches', 'لا توجد نتائج') : t('No conversations yet', 'لا توجد محادثات بعد')}</p>}
      {Array.from(groups, ([label, rows]) => <div className="library-group" key={label}>
        <h3>{label}</h3>
        {rows.map(row => <div className={`library-row${row.conversation_id === activeId ? ' current' : ''}`} key={row.conversation_id}>
          {editing?.id === row.conversation_id ? <form className="rename-form" onSubmit={event => {event.preventDefault(); if (editing.title.trim()) void change(row.conversation_id, {title: editing.title.trim()})}}>
            <input className="field-input" aria-label={t('Conversation title', 'عنوان المحادثة')} value={editing.title} maxLength={120} onChange={event => setEditing({id: row.conversation_id, title: event.target.value})} />
            <button className="quiet-button" type="submit" disabled={!editing.title.trim() || busy || mutating}>{t('Save', 'حفظ')}</button>
            <button className="quiet-button" type="button" disabled={mutating} onClick={() => setEditing(null)}>{t('Cancel', 'إلغاء')}</button>
          </form> : <>
            <button type="button" className="library-open" dir={directionForText(row.title)} title={row.title} aria-current={row.conversation_id === activeId ? 'true' : undefined} disabled={busy || mutating} onClick={() => open(row)}>{row.title}</button>
            <div className="library-row-actions">
              <button className="quiet-button" type="button" aria-label={t('Rename', 'إعادة تسمية') + ': ' + row.title} title={t('Rename', 'إعادة تسمية')} disabled={busy || mutating} onClick={() => setEditing({id: row.conversation_id, title: row.title})}>✎</button>
              <button className="quiet-button" type="button" aria-label={(row.pinned ? t('Unpin', 'إلغاء التثبيت') : t('Pin', 'تثبيت')) + ': ' + row.title} title={row.pinned ? t('Unpin', 'إلغاء التثبيت') : t('Pin', 'تثبيت')} aria-pressed={row.pinned} disabled={busy || mutating} onClick={() => void change(row.conversation_id, {pinned: !row.pinned})}>{row.pinned ? '★' : '☆'}</button>
              <button className="quiet-button library-delete" type="button" aria-label={t('Delete', 'حذف') + ': ' + row.title} title={t('Delete', 'حذف')} disabled={busy || mutating} onClick={() => setDeleting(row)}>×</button>
            </div>
          </>}
        </div>)}
      </div>)}
      {deleting && <div className="library-confirm" role="group" aria-label={t('Confirm deletion', 'تأكيد الحذف')}>
        <p>{t('Permanently delete this conversation, its messages, citations, summaries and linked memories?', 'حذف المحادثة ورسائلها واستشهاداتها وملخصاتها وذكرياتها المرتبطة نهائياً؟')}</p>
        <p dir="auto">{deleting.title}</p>
        <button className="control-button library-delete" type="button" disabled={busy || mutating} onClick={() => void remove()}>{t('Delete permanently', 'حذف نهائي')}</button>
        <button className="control-button" type="button" disabled={mutating} onClick={() => setDeleting(null)}>{t('Cancel', 'إلغاء')}</button>
      </div>}
      {(offset > 0 || hasMore) && <div className="library-pagination">
        <button type="button" className="quiet-button" disabled={offset === 0 || loading || busy} onClick={() => setOffset(value => Math.max(0, value - 50))}>{t('Previous', 'السابق')}</button>
        <button type="button" className="quiet-button" disabled={!hasMore || loading || busy} onClick={() => setOffset(value => value + 50)}>{t('Next', 'التالي')}</button>
      </div>}
    </>}
  </section>
}

import { chatStarters } from '../workspace/starters'
import { useEffect, useRef, useState } from 'react'

import type { Locale } from '../../i18n/translations'
import { translate } from '../../i18n/translations'
import { FileImport } from '../knowledge/FileImport'
import { CitationPanel } from '../knowledge/CitationPanel'
import { directionForText } from './direction'
import { CopyButton, MessageContent } from './MessageContent'

import type { useChat, ChatFailure } from './useChat'

interface Props {
  onSettings: () => void
  locale: Locale
  chat: ReturnType<typeof useChat>
  apiKey: string
}

function errorText(
  locale: Locale,
  error: ChatFailure,
) {
  const messages: Record<
    ChatFailure,
    [string, string]
  > = {
    missing_key: [
      'Enter the API key in Settings.',
      'أدخل مفتاح API في الإعدادات.',
    ],
    invalid_message: [
      'Invalid message or context budget exceeded.',
      'رسالة غير صالحة أو تجاوز ميزانية السياق.',
    ],
    unauthorized: [
      'Authentication or permission failed.',
      'فشلت المصادقة أو الصلاحيات.',
    ],
    rate_limit: [
      'Too many requests.',
      'طلبات كثيرة. انتظر قليلاً.',
    ],
    unavailable: [
      'AI provider unavailable.',
      'مزود الذكاء الاصطناعي غير متاح.',
    ],
    conflict: [
      'Conversation conflict.',
      'تعارض في المحادثة.',
    ],
    timeout: [
      'Request timed out.',
      'انتهت مهلة الطلب.',
    ],
    failed: [
      'Request failed.',
      'فشل الطلب.',
    ],
    cancelled: [
      'Streaming stopped in the browser.',
      'تم إيقاف البث في المتصفح.',
    ],
    invalid_id: [
      'Invalid conversation ID.',
      'معرّف المحادثة غير صالح.',
    ],
    not_found: [
      'Conversation not found.',
      'المحادثة غير موجودة.',
    ],
    cloud_unavailable: ['Cloud requires a configured provider, a fresh chat, public data and explicit consent.', 'السحابة تتطلب مزوداً مهيأ ومحادثة جديدة وبيانات عامة وموافقة صريحة.'],
    cloud_uncertain: ['Cloud outcome is uncertain. Check the conversation library before retrying. Start a new chat if needed.', 'نتيجة الطلب السحابي غير مؤكدة. تحقق من سجل المحادثات قبل إعادة الإرسال. ابدأ محادثة جديدة عند الحاجة.'],
    invalid_citations: ['The model did not produce valid source citations. Reload history and try a shorter question or a new chat.', 'لم ينتج النموذج استشهادات صحيحة. استعد السجل وجرّب سؤالاً أقصر أو محادثة جديدة.'],
    blocked: ['Response blocked by backend security policy.', 'حُجبت الإجابة بواسطة سياسة أمان الخادم.'],
    sync_required: [
      'Reload conversation history before sending.',
      'استعد سجل المحادثة قبل الإرسال.',
    ],
  }

  return translate(locale, ...messages[error])
}

export function ChatPage({ locale, chat, apiKey, onSettings }: Props) {
  const t = (en: string, ar: string) =>
    translate(locale, en, ar)

  const [restoreId, setRestoreId] = useState('')
  const [historyOpen, setHistoryOpen] = useState(false)
  const [fileOpen, setFileOpen] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [indexedFile, setIndexedFile] = useState('')
  const [atLatest, setAtLatest] = useState(true)
  const composerRef = useRef<HTMLTextAreaElement>(null)

  const messagesRef = useRef<HTMLDivElement>(null)

  const followLatest = useRef(true)
  const maxMessage = chat.useRag ? 2000 : 4000
  const canSend = !uploading && !chat.busy && !chat.needsSync && Boolean(chat.draft.trim()) && Array.from(chat.draft.trim()).length <= maxMessage
  const suggestions = chatStarters(locale)

  function sendMessage() {
    if (!canSend) return
    followLatest.current = true
    setAtLatest(true)
    const cloud = chat.routeMode === 'cloud'
    if (cloud && !window.confirm(t('Send this exact message to a configured third-party cloud provider? Confirm that it contains only public information and no personal data, secrets, or private context. The provider may retain it.', 'إرسال هذه الرسالة إلى مزود سحابي خارجي؟ أكد أنها تحتوي فقط على معلومات عامة دون بيانات شخصية أو أسرار أو سياق خاص. قد يحتفظ المزود بها.'))) return
    void chat.send(cloud)
  }

  useEffect(() => {
    const element = messagesRef.current

    if (element && followLatest.current) {
      element.scrollTop = element.scrollHeight
    }
  }, [chat.messages, chat.partial, chat.pending, chat.busy])

  return (
    <section className="chat-workspace" aria-label={t('Chat workspace', 'مساحة المحادثة')}>
      <div className="chat-top">
      <div className="chat-toolbar">
        <span className="local-label">
          <span className="route-dot" aria-hidden="true" />
          {chat.routeMode === 'cloud' ? t('Cloud · public only','سحابي · عام فقط') : chat.routeMode === 'auto' ? t('Auto · local only','تلقائي · محلي فقط') : t('Local only', 'محلي فقط')}
          {chat.provider && <span className="provider-name" dir="auto">{t('Last:', 'الأخير:')} {chat.model ?? chat.provider} {chat.location ? `· ${chat.location}` : ''}</span>}
        </span>
        <div className="toolbar-actions">
        <select className="control-button route-select" aria-label={t('Routing mode','وضع التوجيه')} value={chat.routeMode} disabled={chat.busy||uploading} onChange={event=>chat.setRouteMode(event.target.value as 'local'|'auto'|'cloud')}>
          <option value="local">{t('Local','محلي')}</option>
          <option value="auto">{t('Auto (local)','تلقائي (محلي)')}</option>
          <option value="cloud" disabled={!chat.canCloud}>{t('Cloud (new public chat)','سحابي (محادثة عامة جديدة)')}</option>
        </select>
        <button
          className="control-button toolbar-button" type="button"
          aria-label={t("History", "السجل")} title={t("History", "السجل")}
          aria-expanded={historyOpen || chat.needsSync} aria-controls="history-panel"
          onClick={() => setHistoryOpen(v => !v)}
        ><span aria-hidden="true" className="action-symbol">↺</span><span className="toolbar-label">{t("History", "السجل")}</span></button>
        <button
          className="control-button toolbar-button new-chat-button"
          type="button"
          aria-label={t("New chat", "محادثة جديدة")} title={t("New chat", "محادثة جديدة")}
          disabled={chat.busy || uploading}
          onClick={() => {
            if (chat.draft.trim() && !window.confirm(t('Discard the current draft?', 'حذف المسودة الحالية؟'))) return
            followLatest.current = true
            setHistoryOpen(false)
            setFileOpen(false)
            setIndexedFile('')
            setRestoreId('')
            setAtLatest(true)
            chat.newChat()
            composerRef.current?.focus()
          }}
        >
          <span aria-hidden="true" className="action-symbol">+</span><span className="toolbar-label">{t('New chat', 'محادثة جديدة')}</span>
        </button>
        </div>
      </div>
      {chat.routeMode==='cloud'&&<p className="knowledge-note cloud-warning">{t('Single public message only. No history, memory, files or streaming. Explicit consent at send.','رسالة عامة واحدة فقط، دون سجل أو ذاكرة أو ملفات أو بث. تأكيد صريح عند الإرسال.')}</p>}
      <div id="history-panel"  className="history-panel" hidden={!historyOpen && !chat.needsSync}>
      {chat.conversationId && (
        <div className="conversation-info">
          <span>
            {t('Conversation ID', 'معرّف المحادثة')}
          </span>

          <code dir="ltr">{chat.conversationId}</code>
          <CopyButton text={chat.conversationId} locale={locale} />

          <button
            type="button"
            className="control-button"
            disabled={chat.busy}
            onClick={() => {
              if (chat.conversationId) {
                void chat.restore(chat.conversationId)
              }
            }}
          >
            {t('Reload history', 'استعادة السجل')}
          </button>
        </div>
      )}

      <form
        className="restore-form"
        onSubmit={(event) => {
          event.preventDefault()
          if (chat.draft.trim() && restoreId.trim().toLowerCase() !== chat.conversationId &&
              !window.confirm(t('Discard the current draft?', 'حذف المسودة الحالية؟'))) return
          followLatest.current = true
          setAtLatest(true)
          void chat.restore(restoreId, true)
        }}
      >
        <input
          value={restoreId}
          onChange={(event) =>
            setRestoreId(event.target.value)
          }
          className="field-input"
          disabled={chat.busy}
          dir="ltr"
          aria-label={
            t('Conversation ID', 'معرّف المحادثة')
          }
          placeholder={
            t('Enter conversation ID', 'أدخل معرّف المحادثة')
          }
        />

        <button
          type="submit"
          className="control-button"
          disabled={chat.busy || !restoreId.trim()}
        >
          {t('Restore', 'استعادة')}
        </button>
      </form>
      </div>
      </div>
      <div className="message-area">
      <div
        ref={messagesRef}
        className="chat-messages"
        role="log"
        tabIndex={0}
        aria-label={t('Conversation messages', 'رسائل المحادثة')}
        aria-live="polite"
        onScroll={(event) => {
          const box = event.currentTarget

          followLatest.current =
            box.scrollHeight -
            box.clientHeight -
            box.scrollTop < 80
          setAtLatest(followLatest.current)
        }}
      >
        {chat.messages.length === 0 && !chat.busy && (
          <div className="chat-empty">
            <img className="welcome-logo" src="/aql-icon-192.png" alt="" width={60} height={60}/>
            <h2>
              {t('How can I help?', 'كيف يمكنني مساعدتك؟')}
            </h2>
            {!apiKey && <button type="button" className="control-button welcome-connect" onClick={onSettings}>{t('Connect to your backend','اتصل بالخادم المحلي')}</button>}
            <div className="suggestions starter-grid">
              {suggestions.map((suggestion) => (
                <button type="button" className="suggestion-button" key={suggestion.id} aria-label={suggestion.prompt}
                  onClick={() => {
                    if (chat.draft.trim() && !window.confirm(t('Replace the current draft?', 'استبدال المسودة الحالية؟'))) return
                    chat.setDraft(suggestion.prompt)
                    composerRef.current?.focus()
                  }}>
                  <span className="starter-symbol" aria-hidden="true">{suggestion.symbol}</span><span className="starter-copy"><strong>{suggestion.title}</strong><span>{suggestion.prompt}</span></span>
                </button>
              ))}
            </div>
          </div>
        )}

        {chat.messages.map((message) => (
          <article
            key={message.id}
            className={`chat-message ${message.role}`}
          >
            <div className="message-meta"><strong>
              {message.role === 'user'
                ? t('You', 'أنت')
                : 'AQL AI'}
            </strong>
            <CopyButton text={message.content} locale={locale} />
            </div>
            {message.role === 'assistant'
              ? <MessageContent text={message.content} locale={locale} />
              : <p dir={directionForText(message.content)}>{message.content}</p>}
            {message.role === 'assistant' && message.rag && <CitationPanel rag={message.rag} locale={locale} apiKey={apiKey} />}
          </article>
        ))}

        {chat.pending && (
          <article className="chat-message user">
            <strong>{t('You', 'أنت')}</strong>
            <p dir={directionForText(chat.pending)}>{chat.pending}</p>
          </article>
        )}

        {chat.partial && (
          <article className="chat-message assistant">
            <strong>AQL AI</strong>
            <p dir={directionForText(chat.partial)} className="partial-text">{chat.partial}</p>
          </article>
        )}

        {chat.busy && (
          <p role="status" className="chat-loading">
            {chat.stopping
              ? t('Stopping...', 'جارٍ الإيقاف...')
              : chat.pending
                ? chat.useRag ? t('Retrieving and validating sources…','جارٍ الاسترجاع والتحقق من المصادر…') : chat.useMemory ? t('Retrieving local memory…','جارٍ استرجاع الذاكرة المحلية…') : t('Generating...', 'جارٍ التوليد...')
                : t('Loading history...', 'جارٍ استعادة السجل...')}
          </p>
        )}
      </div>

      {!atLatest && (
        <button type="button" className="jump-latest control-button" onClick={() => {
          followLatest.current = true
          setAtLatest(true)
          const box = messagesRef.current
          if (box) box.scrollTop = box.scrollHeight
        }}>{t('↓ Latest', '↓ أحدث رسالة')}</button>
      )}
      </div>

      {(chat.error || chat.needsSync) && (
        <div className="chat-notices">
      {chat.error && (
        <div role="alert" className="chat-error">
          {errorText(locale, chat.error)}
        </div>
      )}

      {chat.needsSync && (
        <div role="alert" className="chat-error">
          {t(
            chat.conversationId ? 'Reload history and check whether the message was saved before retrying.' : 'Check the conversation library before starting a new request.',
            chat.conversationId ? 'استعد السجل وتحقق من حفظ الرسالة قبل إعادة إرسالها.' : 'تحقق من سجل المحادثات قبل بدء طلب جديد.',
          )}
        </div>
      )}

        </div>
      )}
      <form
        className="chat-composer"
        onSubmit={(event) => {
          event.preventDefault()
          sendMessage()
        }}
      >
        <textarea
          ref={composerRef}
          value={chat.draft}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
              event.preventDefault()
              sendMessage()
            }
          }}
          onChange={(event) =>
            chat.setDraft(event.target.value)
          }
          disabled={chat.busy}
          maxLength={maxMessage}
          rows={1}
          dir={directionForText(chat.draft)}
          aria-label={t('Message', 'الرسالة')}
          placeholder={
            t('Write your message...', 'اكتب رسالتك...')
          }
        />

        {fileOpen && <div className="composer-file-panel">
          {!apiKey && <p className="knowledge-note">{t('Verify the API key in Settings first.','تحقق من مفتاح الخادم في الإعدادات أولاً.')}</p>}
          <FileImport locale={locale} apiKey={apiKey} disabled={chat.busy} onBusyChange={setUploading}
            onUploaded={document=>{setIndexedFile(document.source);chat.setUseRag(true);setFileOpen(false)}}/>
        </div>}
        {indexedFile && <p className="indexed-notice">{t('Added to knowledge:', 'أضيف إلى المعرفة:')} <bdi>{indexedFile}</bdi> <button className="quiet-button" type="button" aria-label={t('Dismiss notification','إغلاق الإشعار')} onClick={()=>setIndexedFile('')}>×</button></p>}
        <div className="composer-footer">
          <div className="composer-tools">
            <button type="button" className="icon-control" aria-label={t('Add text file to knowledge','إضافة ملف نصي للمعرفة')} title={t('Add text file to knowledge','إضافة ملف نصي للمعرفة')} aria-expanded={fileOpen} disabled={chat.busy || uploading} onClick={()=>setFileOpen(v=>!v)}>＋</button>
            <button type="button" className={`control-button rag-toggle${chat.useRag?' enabled':''}`} aria-label={t('Use local knowledge','استخدام المعرفة المحلية')} aria-pressed={chat.useRag} disabled={chat.busy || uploading} onClick={()=>chat.setUseRag(!chat.useRag)} title={t('Search all indexed local knowledge','البحث في جميع المعرفة المحلية المفهرسة')}>▤ {t('Knowledge','المعرفة')}</button>
            <button type="button" className={`control-button rag-toggle${chat.useMemory?' enabled':''}`} aria-label={t('Use local memory','استخدام الذاكرة المحلية')} aria-pressed={chat.useMemory} disabled={chat.busy || uploading} onClick={()=>chat.setUseMemory(!chat.useMemory)} title={t('Use relevant saved memories locally instead of knowledge','استرجاع الذكريات المحلية ذات الصلة بدلاً من المعرفة')}>◇ {t('Memory','الذاكرة')}</button>
          </div>
          <span className="character-count">
            {Array.from(chat.draft).length}/{maxMessage} · {t('Shift+Enter for new line', 'Shift+Enter لسطر جديد')}
          </span>

          {chat.pending ? (
            <button
              type="button"
              className="stop-button composer-action"
              aria-label={t("Stop", "إيقاف")} title={t("Stop", "إيقاف")}
              disabled={chat.stopping}
              onClick={chat.stop}
            >
              <span className="stop-symbol" aria-hidden="true" />
            </button>
          ) : (
            <button
              type="submit"
              className="send-button composer-action"
              aria-label={t("Send", "إرسال")} title={t("Send", "إرسال")}
              disabled={!canSend}
            >
              <span aria-hidden="true">↑</span>
            </button>
          )}
        </div>
      </form>
    </section>
  )
}

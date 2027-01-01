import { useState } from 'react'
import { directionForText } from './direction'
import { parseInline, parseMarkdown } from './markdown'
import type { Locale } from '../../i18n/translations'

export function CopyButton({ text, locale, code = false }: { text: string; locale: Locale; code?: boolean }) {
  const [status, setStatus] = useState<'idle' | 'copied' | 'failed'>('idle')
  const label = locale === 'ar'
    ? (status === 'copied' ? 'تم النسخ' : status === 'failed' ? 'تعذر النسخ' : code ? 'نسخ الكود' : 'نسخ')
    : (status === 'copied' ? 'Copied' : status === 'failed' ? 'Copy failed' : code ? 'Copy code' : 'Copy')
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setStatus('copied')
    } catch {
      setStatus('failed')
    }
  }
  return <button className={`quiet-button ${code ? "code-copy" : "message-copy"}`} type="button" onClick={() => void copy()} aria-label={label} title={label}><span aria-hidden="true">{status === "copied" ? "✓" : status === "failed" ? "!" : "⧉"}</span>{code && <span>{label}</span>}</button>
}

function InlineText({ text }: { text: string }) {
  return <>{parseInline(text).map((token, i) => {
    if (token.kind === 'strong') return <strong key={i}>{token.text}</strong>
    if (token.kind === 'em') return <em key={i}>{token.text}</em>
    if (token.kind === 'code') return <code key={i} dir="ltr">{token.text}</code>
    return <span key={i}>{token.text}</span>
  })}</>
}

export function MessageContent({ text, locale }: { text: string; locale: Locale }) {
  return <div className="message-content" dir={directionForText(text)}>{parseMarkdown(text).map((block, i) => {
    if (block.kind === 'code') return <div className="code-block" key={i} dir="ltr">
      <div className="code-toolbar"><span>{block.language || 'text'}</span><CopyButton text={block.text} locale={locale} code /></div>
      <pre tabIndex={0}><code>{block.text}</code></pre>
    </div>
    if (block.kind === 'list') {
      const List = block.ordered ? 'ol' : 'ul'
      return <List key={i} dir={directionForText(block.items.join(" "))}>{block.items.map((item, j) => <li key={j} dir={directionForText(item)}><InlineText text={item} /></li>)}</List>
    }
    if (block.kind === 'heading') return <p className="message-heading" key={i} dir={directionForText(block.text)} role="heading" aria-level={Math.min(6, (block.level ?? 1) + 2)}><InlineText text={block.text} /></p>
    return <p key={i} dir={directionForText(block.text)}><InlineText text={block.text} /></p>
  })}</div>
}

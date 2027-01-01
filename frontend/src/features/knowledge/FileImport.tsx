import { useEffect, useRef, useState } from 'react'
import { MAX_UPLOAD_BYTES, uploadDocument, validateUpload, type KnowledgeDocument } from '../../api/knowledge'
import type { Locale } from '../../i18n/translations'

interface Props {
  apiKey: string
  locale: Locale
  disabled?: boolean
  onUploaded: (document: KnowledgeDocument) => void
  onBusyChange?: (busy: boolean) => void
}

export function FileImport({apiKey, locale, disabled, onUploaded, onBusyChange}: Props) {
  const t = (en: string, ar: string) => locale === 'ar' ? ar : en
  const [file,setFile] = useState<File | null>(null)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [done,setDone] = useState('')
  const locked = useRef(false)
  const input = useRef<HTMLInputElement>(null)
  const mounted = useRef(false)
  useEffect(()=>{mounted.current=true; return ()=>{mounted.current=false}},[])

  async function submit() {
    if (!file || !apiKey || disabled || locked.current) return
    locked.current = true
    setBusy(true)
    onBusyChange?.(true)
    setError('')
    setDone('')
    try {
      const document = await uploadDocument(apiKey,file)
      if (!mounted.current) return
      setDone(document.source)
      setFile(null)
      if (input.current) input.current.value = ''
      onUploaded(document)
    } catch {
      if (mounted.current) setError('upload')
    } finally {
      locked.current = false
      if (mounted.current) {setBusy(false);onBusyChange?.(false)}
    }
  }

  return <div className="file-import">
    <p className="knowledge-note">{t('TXT or Markdown, UTF-8, up to 256 KB. Added to the persistent local knowledge base, not attached privately to one chat.', 'ملفات TXT أو Markdown بترميز UTF-8، حتى 256 كيلوبايت. تُضاف إلى قاعدة المعرفة المحلية الدائمة، وليست مرفقاً خاصاً بمحادثة واحدة.')}</p>
    <label className="file-chooser">
      <span aria-hidden="true">＋</span>
      <span>{t('Choose text file', 'اختر ملفاً نصياً')}</span>
      <input ref={input} type="file" aria-label={t('Choose text file','اختر ملفاً نصياً')} accept=".txt,.md,text/plain,text/markdown" disabled={!apiKey || disabled || busy} onChange={event=>{
        setError('')
        setDone('')
        const selected = event.target.files?.[0] ?? null
        if (!selected) {setFile(null); return}
        try {validateUpload(selected); setFile(selected)}
        catch {setFile(null); setError('format'); event.target.value = ''}
      }}/>
    </label>
    {file && <div className="file-preview"><span dir="auto">{file.name}</span><small dir="ltr">{Math.ceil(file.size/1024)} / {MAX_UPLOAD_BYTES/1024} KB</small>
      <button type="button" className="quiet-button" aria-label={t('Remove selection','إزالة الاختيار')} disabled={busy} onClick={()=>{setFile(null);if(input.current)input.current.value=''}}>×</button></div>}
    <button type="button" className="control-button knowledge-primary" disabled={!apiKey || disabled || busy || !file} onClick={()=>void submit()}>{busy ? t('Indexing…','جارٍ الفهرسة…') : t('Add to knowledge base','إضافة إلى قاعدة المعرفة')}</button>
    {error && <p role="alert" className="library-error">{error==='format' ? t('Unsupported filename, format or size.','اسم الملف أو صيغته أو حجمه غير مدعوم.') : t('Upload failed. Check UTF-8 text, connection and API key. Refresh the document list before retrying.','فشل الرفع. تحقق من الترميز والاتصال والمفتاح. حدّث قائمة المستندات قبل المحاولة.')}</p>}
    {done && <p role="status" className="knowledge-success">{t('Indexed:', 'تمت الفهرسة:')} <span dir="auto">{done}</span></p>}
  </div>
}

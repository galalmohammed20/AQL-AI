import { useEffect, useRef, useState } from 'react'
import { deleteDocument, knowledgeStats, listDocuments, searchKnowledge, type KnowledgeDocument, type KnowledgeHit, type KnowledgeStats, type RetrievalMethod } from '../../api/knowledge'
import type { Locale } from '../../i18n/translations'
import { FileImport } from './FileImport'

interface Props {
  apiKey: string
  locale: Locale
  chatBusy: boolean
  onSettings: () => void
  onAsk: (message: string) => void
}

export function KnowledgePage({ apiKey, locale, chatBusy, onSettings, onAsk }: Props) {
  const t = (en: string, ar: string) => locale === 'ar' ? ar : en
  const [documents,setDocuments] = useState<KnowledgeDocument[]>([])
  const [stats,setStats] = useState<KnowledgeStats | null>(null)
  const [offset,setOffset] = useState(0)
  const [revision,setRevision] = useState(0)
  const [loading,setLoading] = useState(false)
  const [query,setQuery] = useState('')
  const [searchedQuery,setSearchedQuery] = useState('')
  const [method,setMethod] = useState<RetrievalMethod>('reranked')
  const [hits,setHits] = useState<KnowledgeHit[] | null>(null)
  const [searching,setSearching] = useState(false)
  const [deleting,setDeleting] = useState<KnowledgeDocument | null>(null)
  const [removing,setRemoving] = useState(false)
  const [error,setError] = useState('')
  const locked = useRef(false)

  useEffect(()=>{
    if (!apiKey) return
    const controller=new AbortController()
    const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])
    setLoading(true)
    setError('')
    void Promise.all([listDocuments(apiKey,offset,signal),knowledgeStats(apiKey,signal)])
      .then(([rows,totals])=>{ if(!controller.signal.aborted){setDocuments(rows);setStats(totals)} })
      .catch(()=>{ if(!controller.signal.aborted){setError('load');setDocuments([]);setStats(null)} })
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[apiKey,offset,revision])

  function refresh() {setRevision(value=>value+1)}

  async function search() {
    if (!apiKey || !query.trim() || searching || removing) return
    const term=query.trim()
    setSearching(true)
    setError('')
    setHits(null)
    try {setHits(await searchKnowledge(apiKey,term,method));setSearchedQuery(term)}
    catch {setError('search')}
    finally {setSearching(false)}
  }

  async function remove() {
    if (!deleting || locked.current || chatBusy || searching) return
    locked.current=true
    setRemoving(true)
    setError('')
    try {
      await deleteDocument(apiKey,deleting.document_id)
      setDeleting(null)
      setHits(null)
      setOffset(0)
      refresh()
    } catch {setError('delete')}
    finally {locked.current=false;setRemoving(false)}
  }

  if (!apiKey) return <section className="content-panel"><p>{t('Verify the backend API key to manage local knowledge.','تحقق من مفتاح الخادم لإدارة المعرفة المحلية.')}</p><button className="control-button" type="button" onClick={onSettings}>{t('Open Settings','فتح الإعدادات')}</button></section>
  return <section className="knowledge-workspace">
    <div className="knowledge-stats">
      {([
        [t('Documents','المستندات'),stats?.documents],
        [t('Chunks','المقاطع'),stats?.chunks],
        [t('Embeddings','التضمينات'),stats?.embeddings]
      ] as const).map(([label,value])=><div key={label} className="knowledge-stat"><span>{label}</span><strong>{value ?? '—'}</strong></div>)}
    </div>
    <div className="knowledge-columns">
      <section className="knowledge-panel">
        <h2>{t('Add documents','إضافة مستندات')}</h2>
        <FileImport apiKey={apiKey} locale={locale} disabled={chatBusy || removing || searching} onUploaded={()=>{setOffset(0);setHits(null);refresh()}}/>
      </section>
      <section className="knowledge-panel">
        <h2>{t('Search local knowledge','بحث المعرفة المحلية')}</h2>
        <form className="knowledge-search" onSubmit={event=>{event.preventDefault();void search()}}>
          <input className="field-input" aria-label={t('Knowledge search','بحث المعرفة')} placeholder={t('Search documents…','ابحث في المستندات…')} maxLength={2000} value={query} onChange={event=>setQuery(event.target.value)} disabled={searching}/>
          <label>{t('Retrieval method','طريقة الاسترجاع')}
            <select className="field-input" value={method} onChange={event=>setMethod(event.target.value as RetrievalMethod)} disabled={searching}>
              <option value="reranked">{t('Reranked','إعادة ترتيب')}</option><option value="hybrid">{t('Hybrid','هجين')}</option><option value="keyword">{t('Keyword','كلمات مفتاحية')}</option><option value="vector">{t('Vector','متجهي')}</option>
            </select>
          </label>
          <div className="knowledge-actions">
            <button className="control-button knowledge-primary" type="submit" disabled={searching || removing || !query.trim()}>{searching?t('Searching…','جارٍ البحث…'):t('Search','بحث')}</button>
            <button type="button" className="control-button" disabled={chatBusy || removing || !query.trim()} onClick={()=>onAsk(query.trim())}>{t('Ask with knowledge','اسأل باستخدام المعرفة')}</button>
          </div>
        </form>
      </section>
    </div>
    {error && <p role="alert" className="library-error">{t('Knowledge operation failed. Refresh before retrying.','فشلت عملية المعرفة. حدّث القائمة قبل المحاولة مجدداً.')}</p>}
    {hits !== null && <section className="knowledge-panel"><h2>{t('Search results','نتائج البحث')} ({hits.length})</h2><p className="knowledge-note" dir="auto">{searchedQuery}</p>
      {hits.length===0 && <p>{t('No matching references.','لا توجد مصادر مطابقة.')}</p>}
      {hits.map(hit=><article className="knowledge-hit" key={hit.chunk_id}><div className="knowledge-hit-meta"><strong dir="auto">{hit.source}</strong><span>{hit.method} · {hit.score.toFixed(3)}</span></div><p dir="auto">{hit.text}</p></article>)}
    </section>}
    <section className="knowledge-panel">
      <div className="knowledge-list-header"><h2>{t('Indexed documents','المستندات المفهرسة')}</h2><button className="control-button" type="button" disabled={loading || removing} onClick={refresh}>{t('Refresh','تحديث')}</button></div>
      {loading && <p role="status">{t('Loading…','جارٍ التحميل…')}</p>}
      {!loading && documents.length===0 && <p className="knowledge-note">{t('No documents on this page.','لا توجد مستندات في هذه الصفحة.')}</p>}
      {documents.map(document=><article className="knowledge-doc" key={document.document_id}>
        <div className="knowledge-doc-icon" aria-hidden="true">{document.media_type==='text/markdown'?'MD':'TXT'}</div>
        <div className="knowledge-doc-info"><strong dir="auto">{document.title}</strong><span dir="auto">{document.source}</span><small>{Math.ceil(document.size_bytes/1024)} KB · {document.chunk_count} {t('chunks','مقاطع')} · <bdi>{document.sha256.slice(0,8)}</bdi></small></div>
        {deleting?.document_id===document.document_id ? <div className="knowledge-confirm"><p>{t('Remove this document from retrieval? Existing chat citations remain.', 'إزالة المستند من الاسترجاع؟ تبقى استشهادات المحادثات السابقة.')}</p><button className="control-button library-delete" type="button" disabled={chatBusy || removing || searching} onClick={()=>void remove()}>{t('Confirm removal','تأكيد الإزالة')}</button><button className="quiet-button" type="button" disabled={removing} onClick={()=>setDeleting(null)}>{t('Cancel','إلغاء')}</button></div> : <button className="icon-control library-delete" type="button" aria-label={t('Remove','إزالة')+': '+document.title} title={t('Remove from knowledge','إزالة من المعرفة')} disabled={chatBusy || removing || searching} onClick={()=>setDeleting(document)}>×</button>}
      </article>)}
      {(offset>0 || documents.length===50)&&<div className="library-pagination"><button type="button" className="control-button" disabled={loading||offset===0||removing} onClick={()=>setOffset(v=>Math.max(0,v-50))}>{t('Previous','السابق')}</button><button type="button" className="control-button" disabled={loading||documents.length<50||removing} onClick={()=>setOffset(v=>v+50)}>{t('Next','التالي')}</button></div>}
    </section>
  </section>
}

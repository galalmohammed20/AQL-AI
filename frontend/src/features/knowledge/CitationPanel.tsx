import { useEffect, useState } from 'react'
import { getSourceChunk } from '../../api/knowledge'
import type { Citation, RagMetadata } from '../chat/types'
import type { Locale } from '../../i18n/translations'

export function CitationPanel({rag,locale,apiKey}:{rag:RagMetadata;locale:Locale;apiKey:string}) {
  const t=(en:string,ar:string)=>locale==='ar'?ar:en
  const [open,setOpen]=useState<string | null>(null)
  const [preview,setPreview]=useState('')
  const [loading,setLoading]=useState(false)
  const [failed,setFailed]=useState(false)
  const [selected,setSelected]=useState<Citation | null>(null)
  useEffect(()=>{
    let cancelled=false
    setPreview('')
    setFailed(false)
    setLoading(false)
    if (!selected || !apiKey) return
    setLoading(true)
    void getSourceChunk(apiKey,selected).then(chunk=>{if(!cancelled)setPreview(chunk.text)})
      .catch(()=>{if(!cancelled)setFailed(true)})
      .finally(()=>{if(!cancelled)setLoading(false)})
    return ()=>{cancelled=true}
  },[selected,apiKey])
  if (rag.rag_status!=='cited') return <p className="rag-status">{rag.rag_status==='no_references'?t('Knowledge: no matching references.','المعرفة: لم توجد مصادر مطابقة.'):t('Knowledge: insufficient context budget.','المعرفة: ميزانية السياق غير كافية.')}</p>
  return <section className="citation-panel" aria-label={t('Sources','المصادر')}>
    <div className="citation-title">{t('Sources','المصادر')} ({rag.citations.length})</div>
    <div className="citation-list">{rag.citations.map(c=><button key={c.label} className="citation-chip" type="button" aria-expanded={open===c.label} disabled={!apiKey} onClick={()=>{if(open===c.label){setOpen(null);setSelected(null)}else{setOpen(c.label);setSelected(c)}}}><bdi>[{c.label}]</bdi><span dir="auto">{c.source}</span></button>)}</div>
    {open && selected && <div className="citation-preview">
      <small dir="ltr">{selected.start}–{selected.end}</small>
      {!apiKey ? <p>{t('Verify the key to preview the source.','تحقق من المفتاح لعرض المصدر.')}</p> : loading ? <p role="status">{t('Loading source…','جارٍ تحميل المصدر…')}</p> : failed ? <p role="alert">{t('Source unavailable or removed from knowledge.','المصدر غير متاح أو أزيل من قاعدة المعرفة.')}</p> : <p dir="auto">{preview}</p>}
    </div>}
  </section>
}

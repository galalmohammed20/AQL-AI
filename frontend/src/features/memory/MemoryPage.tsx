import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import { createMemory, deleteMemory, listMemories, searchMemories, updateMemory, type MemoryKind, type MemoryRecord, type MemoryMatch } from '../../api/memory'
import type { Locale } from '../../i18n/translations'

interface Props {
  apiKey:string
  locale:Locale
  chatBusy:boolean
  onSettings:()=>void
  onAsk:(message:string)=>void
}
type Notice = 'saved' | 'deleted' | 'auth' | 'missing' | 'invalid' | 'failed' | 'uncertain'

export function MemoryPage(props:Props) {
  if(!props.apiKey) return <section className="content-panel">
    <p>{props.locale==='ar'?'تحقق من مفتاح الخادم لإدارة الذاكرة المحلية.':'Verify your backend key to manage local memory.'}</p>
    <button type="button" className="control-button" onClick={props.onSettings}>{props.locale==='ar'?'فتح الإعدادات':'Open Settings'}</button>
  </section>
  return <MemoryWorkspace {...props}/>
}

function MemoryWorkspace({apiKey,locale,chatBusy,onAsk}:Props) {
  const t=(en:string,ar:string)=>locale==='ar'?ar:en
  const [rows,setRows]=useState<MemoryRecord[]>([])
  const [filter,setFilter]=useState<MemoryKind|''>('')
  const [query,setQuery]=useState('')
  const [searched,setSearched]=useState('')
  const [matches,setMatches]=useState<MemoryMatch[]|null>(null)
  const [content,setContent]=useState('')
  const [kind,setKind]=useState<MemoryKind>('note')
  const [editing,setEditing]=useState<string|null>(null)
  const [confirmed,setConfirmed]=useState(false)
  const [deleting,setDeleting]=useState<MemoryRecord|null>(null)
  const [loading,setLoading]=useState(true)
  const [working,setWorking]=useState(false)
  const [revision,setRevision]=useState(0)
  const [notice,setNotice]=useState<Notice|null>(null)
  const [needsRefresh,setNeedsRefresh]=useState(false)
  const lock=useRef(false)
  const formRef=useRef<HTMLTextAreaElement>(null)
  const kindLabel=(value:MemoryKind)=>value==='fact'?t('Fact','حقيقة'):value==='preference'?t('Preference','تفضيل'):t('Note','ملاحظة')
  const count=Array.from(content).length
  const disabled=working||chatBusy||loading||needsRefresh

  useEffect(()=>{
    const controller=new AbortController()
    const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(10000)])
    setLoading(true)
    void listMemories(apiKey,filter||undefined,signal).then(data=>{
      if(!controller.signal.aborted){setRows(data);setNeedsRefresh(false)}
    }).catch(error=>{
      if(!controller.signal.aborted){setRows([]);setNeedsRefresh(true);setNotice(error instanceof ApiError&&[401,403].includes(error.status)?'auth':'failed')}
    }).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[apiKey,filter,revision])

  function resetForm(){setEditing(null);setContent('');setKind('note');setConfirmed(false)}
  function refresh(){setLoading(true);setMatches(null);setSearched('');setRevision(v=>v+1)}
  function showError(error:unknown,mutation=false){
    const status=error instanceof ApiError?error.status:0
    setNotice(status===401||status===403?'auth':status===404?'missing':status===422?'invalid':mutation?'uncertain':'failed')
    if(mutation){setNeedsRefresh(true);setConfirmed(false);setDeleting(null)}
  }
  async function save(){
    if(lock.current||disabled||!confirmed||!content.trim()||count>2000)return
    lock.current=true;setWorking(true);setNotice(null)
    try{
      if(editing)await updateMemory(apiKey,editing,content,kind,confirmed)
      else await createMemory(apiKey,content,kind,confirmed)
      resetForm();setNotice('saved');refresh()
    }catch(error){showError(error,true)}
    finally{lock.current=false;setWorking(false)}
  }
  async function remove(){
    if(!deleting||lock.current||disabled)return
    lock.current=true;setWorking(true);setNotice(null)
    try{
      await deleteMemory(apiKey,deleting.memory_id,true)
      if(editing===deleting.memory_id)resetForm()
      setDeleting(null);setNotice('deleted');refresh()
    }catch(error){showError(error,true)}
    finally{lock.current=false;setWorking(false)}
  }
  async function search(){
    if(lock.current||working||loading||!query.trim()||Array.from(query).length>4000)return
    const term=query.trim()
    lock.current=true;setWorking(true);setNotice(null);setMatches(null)
    try{const result=await searchMemories(apiKey,term,filter||undefined);setMatches(result);setSearched(term)}
    catch(error){showError(error)}
    finally{lock.current=false;setWorking(false)}
  }
  function edit(row:MemoryRecord){
    if(disabled)return
    if(content.trim()&&!window.confirm(t('Replace the current memory draft?','استبدال مسودة الذاكرة الحالية؟')))return
    setEditing(row.memory_id);setKind(row.kind);setContent(row.content);setConfirmed(false);setDeleting(null);formRef.current?.focus();formRef.current?.scrollIntoView({block:'nearest'})
  }
  const shown=matches===null?rows:matches.map(match=>match.memory)
  const notices:Record<Notice,string>={
    saved:t('Memory saved.','تم حفظ الذاكرة.'),deleted:t('Memory removed from retrieval.','تم حذف الذاكرة من الاسترجاع.'),
    auth:t('Authentication or permission failed. Verify your key.','فشلت المصادقة أو الصلاحيات. تحقق من المفتاح.'),
    missing:t('Memory no longer exists. Refresh the list.','الذاكرة غير موجودة. حدّث القائمة.'),
    invalid:t('Invalid memory data. Check the content and type.','بيانات الذاكرة غير صالحة. تحقق من النص والنوع.'),
    failed:t('Memory request failed. Refresh before retrying.','فشل طلب الذاكرة. حدّث القائمة قبل المحاولة.'),
    uncertain:t('Save or deletion could not be confirmed. Refresh and check the record before retrying.','تعذر تأكيد الحفظ أو الحذف. حدّث القائمة وتحقق من السجل قبل إعادة المحاولة.')
  }
  return <section className="knowledge-workspace memory-workspace">
    <div className="memory-privacy"><span className="route-dot" aria-hidden="true"/><strong>{t('Local memory · opt-in','ذاكرة محلية · استخدام اختياري')}</strong><p>{t('Stored in the local database, not encrypted at rest. Avoid saving passwords, API keys or other secrets.','تُحفظ في قاعدة البيانات المحلية دون تشفير التخزين. تجنب حفظ كلمات المرور والمفاتيح والأسرار.')}</p></div>
    <div className="knowledge-columns">
      <section className="knowledge-panel">
        <h2>{editing?t('Edit memory','تعديل الذاكرة'):t('Add memory','إضافة ذاكرة')}</h2>
        <form className="knowledge-search memory-form" onSubmit={event=>{event.preventDefault();void save()}}>
          <label>{t('Type','النوع')}<select className="field-input" value={kind} disabled={working} onChange={e=>{setKind(e.target.value as MemoryKind);setConfirmed(false)}}>{(['fact','preference','note'] as const).map(value=><option value={value} key={value}>{kindLabel(value)}</option>)}</select></label>
          <label>{t('Content','المحتوى')}<textarea ref={formRef} className="field-input" rows={4} dir="auto" maxLength={2000} value={content} disabled={working} onChange={e=>{setContent(e.target.value);setConfirmed(false)}} placeholder={t('I prefer Python for network automation.','أفضّل Python لأتمتة الشبكات.')}/></label>
          <span className="knowledge-note">{count}/2000</span>
          <label className="memory-confirm-check"><input type="checkbox" checked={confirmed} disabled={disabled||!content.trim()} onChange={e=>setConfirmed(e.target.checked)}/>{t('I confirm saving this exact content to persistent memory.','أؤكد حفظ هذا النص في الذاكرة الدائمة.')}</label>
          <div className="knowledge-actions"><button type="submit" className="control-button knowledge-primary" disabled={disabled||!confirmed||!content.trim()||count>2000}>{editing?t('Save changes','حفظ التعديلات'):t('Save memory','حفظ الذاكرة')}</button>{editing&&<button className="control-button" type="button" disabled={working} onClick={resetForm}>{t('Cancel edit','إلغاء التعديل')}</button>}</div>
        </form>
      </section>
      <section className="knowledge-panel">
        <h2>{t('Find memories','البحث في الذاكرة')}</h2>
        <form className="knowledge-search" onSubmit={e=>{e.preventDefault();void search()}}>
          <label>{t('Filter by type','تصفية حسب النوع')}<select className="field-input" value={filter} disabled={working} onChange={e=>{setLoading(true);setFilter(e.target.value as MemoryKind|'');setMatches(null);setDeleting(null)}}><option value="">{t('All types','جميع الأنواع')}</option>{(['fact','preference','note'] as const).map(value=><option key={value} value={value}>{kindLabel(value)}</option>)}</select></label>
          <label>{t('Search query','استعلام البحث')}<input className="field-input" dir="auto" value={query} disabled={working} maxLength={4000} onChange={e=>setQuery(e.target.value)} placeholder={t('e.g. Python preference','مثلاً: تفضيل Python')}/></label>
          <div className="knowledge-actions"><button className="control-button knowledge-primary" type="submit" disabled={working||loading||!query.trim()}>{t('Search','بحث')}</button><button className="control-button" type="button" disabled={chatBusy||working||!query.trim()} onClick={()=>onAsk(query.trim())}>{t('Ask with memory','اسأل باستخدام الذاكرة')}</button></div>
          <p className="knowledge-note">{t('Search returns up to 10 keyword matches from the most recent 100 memories in the selected type.','يعرض البحث حتى 10 نتائج من أحدث 100 ذاكرة في النوع المحدد.')}</p>
        </form>
      </section>
    </div>
    {notice&&<p role={notice==='saved'||notice==='deleted'?'status':'alert'} className={notice==='saved'||notice==='deleted'?'knowledge-success':'library-error'}>{notices[notice]}</p>}
    {needsRefresh&&<p className="library-error">{t('Changes are disabled until the list is refreshed.','تم إيقاف التعديلات حتى تحديث القائمة.')}</p>}
    <section className="knowledge-panel">
      <div className="knowledge-list-header"><h2>{matches===null?t('Saved memories','الذكريات المحفوظة'):t('Search results','نتائج البحث')} ({shown.length})</h2><button className="control-button" type="button" disabled={working||loading} onClick={()=>{setNotice(null);setDeleting(null);refresh()}}>{t('Refresh list','تحديث القائمة')}</button></div>
      {matches!==null&&<p className="knowledge-note" dir="auto">{searched}</p>}
      {matches===null&&rows.length===100&&<p className="knowledge-note">{t('Showing up to the latest 100 records. Filter by type to narrow the list.','تُعرض أحدث 100 ذاكرة كحد أقصى. استخدم تصفية النوع.')}</p>}
      {loading&&<p role="status">{t('Loading…','جارٍ التحميل…')}</p>}
      {!loading&&!shown.length&&<p className="knowledge-note">{t('No memories found.','لا توجد ذكريات.')}</p>}
      {!loading&&shown.map(row=><article className="memory-record" key={row.memory_id}>
        <div className="memory-record-top"><span className="memory-kind">{kindLabel(row.kind)}</span><time dateTime={row.updated_at}>{new Date(row.updated_at).toLocaleDateString(locale==='ar'?'ar':'en')}</time></div>
        <p dir="auto">{row.content}</p>
        {row.source_conversation_id&&<small className="knowledge-note">{t('Source conversation:','المحادثة المصدر:')} <bdi>{row.source_conversation_id}</bdi></small>}
        {deleting?.memory_id===row.memory_id?<div className="memory-delete-confirm"><p>{t('Delete this memory permanently from the active index? Previous chat responses and backups may still contain it.','حذف هذه الذاكرة من التخزين النشط؟ قد تبقى في المحادثات السابقة والنسخ الاحتياطية.')}</p><div className="knowledge-actions"><button type="button" className="control-button library-delete" disabled={disabled} onClick={()=>void remove()}>{t('Confirm deletion','تأكيد الحذف')}</button><button type="button" className="control-button" disabled={working} onClick={()=>setDeleting(null)}>{t('Cancel','إلغاء')}</button></div></div>:<div className="knowledge-actions"><button className="control-button" type="button" disabled={disabled} onClick={()=>edit(row)}>{t('Edit','تعديل')}</button><button className="control-button library-delete" type="button" disabled={disabled} onClick={()=>setDeleting(row)}>{t('Delete','حذف')}</button></div>}
      </article>)}
    </section>
  </section>
}

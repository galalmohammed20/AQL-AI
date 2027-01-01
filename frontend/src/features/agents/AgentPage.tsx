import {Fragment,useEffect,useRef,useState} from 'react'
import {ApiError} from '../../api/client'
import {streamAgent,type AgentOptions,type AgentResult,type AgentTool,type AgentContext,type ToolResult} from '../../api/agents'
import type {Locale} from '../../i18n/translations'
import {resultFields,repeatsToolResult} from './agentPresentation'
import {CopyButton,MessageContent} from '../chat/MessageContent'

interface Props{apiKey:string;locale:Locale;chatBusy:boolean;onSettings:()=>void}
export function AgentPage(props:Props){
  if(!props.apiKey)return <section className="content-panel"><p>{props.locale==='ar'?'تحقق من مفتاح الخادم لتشغيل الوكلاء المحليين.':'Verify the backend key to run local agents.'}</p><button type="button" className="control-button" onClick={props.onSettings}>{props.locale==='ar'?'فتح الإعدادات':'Open Settings'}</button></section>
  return <AgentWorkspace {...props}/>
}
function AgentWorkspace({apiKey,locale,chatBusy}:Props){
  const t=(en:string,ar:string)=>locale==='ar'?ar:en
  const [goal,setGoal]=useState('')
  const [tool,setTool]=useState<AgentTool|null>('add_numbers')
  const [context,setContext]=useState<AgentContext>('none')
  const [steps,setSteps]=useState(2)
  const [busy,setBusy]=useState(false)
  const [id,setId]=useState('')
  const [results,setResults]=useState<ToolResult[]>([])
  const [final,setFinal]=useState<AgentResult|null>(null)
  const [error,setError]=useState('')
  const controller=useRef<AbortController|null>(null)
  useEffect(()=>()=>controller.current?.abort(),[])
  const count=Array.from(goal).length
  const names={add_numbers:t('Calculator','الآلة الحاسبة'),network_info:t('CIDR analysis','تحليل CIDR')}
  const statuses={completed:t('Completed','مكتمل'),failed:t('Failed','فشل'),denied:t('Denied','مرفوض'),step_limit:t('Step limit','حد الخطوات'),success:t('Success','ناجح'),error:t('Error','خطأ')}
  function choose(value:AgentTool|null){
    setTool(value);setContext('none');setSteps(value?2:5)
    setGoal(value==='add_numbers'?'Add 17 and 26.':value==='network_info'?'Analyze the network 192.0.2.20/24.':'')
  }
  async function run(){
    if(controller.current||chatBusy||!goal.trim()||count>4000)return
    const options:AgentOptions={goal:goal.trim(),maxSteps:steps,tool,context}
    if(!window.confirm(t('Run this task using the local agent and approved read-only tools?','تشغيل هذه المهمة بواسطة الوكيل المحلي والأدوات المعتمدة للقراءة فقط؟')))return
    const abort=new AbortController();controller.current=abort
    setBusy(true);setId('');setResults([]);setFinal(null);setError('')
    try{
      const result=await streamAgent(apiKey,options,AbortSignal.any([abort.signal,AbortSignal.timeout(180000)]),event=>{
        if(event.type==='started')setId(event.id)
        else setResults(previous=>[...previous,event.result])
      })
      setFinal(result)
    }catch(failure){
      setError(abort.signal.aborted?'stopped':failure instanceof ApiError&&[401,403].includes(failure.status)?'denied':
        failure instanceof ApiError&&failure.status===422?'invalid':failure instanceof Error&&failure.name==='TimeoutError'?'timeout':'failed')
    }finally{controller.current=null;setBusy(false)}
  }
  return <section className="knowledge-workspace agent-workspace">
    <div className="memory-privacy"><span className="route-dot" aria-hidden="true"/><strong>{t('Local execution · approved tools','تنفيذ محلي · أدوات معتمدة')}</strong><p>{t('No shell, file modification or network requests from tools. Agent results are not automatically saved to chat.','لا تنفذ الأدوات أوامر Shell أو تعدل الملفات أو ترسل طلبات شبكية. لا تحفظ النتائج تلقائياً في المحادثات.')}</p></div>
    <section className="knowledge-panel">
      <h2>{t('Choose an agent task','اختر مهمة الوكيل')}</h2>
      <div className="agent-tools">
        {([['add_numbers',names.add_numbers,t('Add two bounded integers','جمع عددين صحيحين')],['network_info',names.network_info,t('Offline IPv4 / IPv6 calculations','حساب الشبكات دون اتصال')],[null,t('Automatic planning','تخطيط تلقائي'),t('Choose from approved tools','اختيار من الأدوات المعتمدة')]] as const).map(([value,label,description])=><button type="button" key={value??'auto'} className="agent-choice" aria-pressed={tool===value} disabled={busy} onClick={()=>{if(goal.trim()&&!window.confirm(t('Replace the current task?','استبدال المهمة الحالية؟')))return;choose(value)}}><strong>{label}</strong><small>{description}</small></button>)}
      </div>
      <form className="knowledge-search" onSubmit={event=>{event.preventDefault();void run()}}>
        <label>{t('Task','المهمة')}<textarea className="field-input" rows={4} maxLength={4000} dir="auto" value={goal} disabled={busy} onChange={event=>setGoal(event.target.value)} placeholder={t('Describe the task…','اشرح المهمة…')}/></label>
        <span className="knowledge-note">{count}/4000</span>
        <div className="agent-options">
          <label>{t('Maximum steps','الحد الأقصى للخطوات')}<select className="field-input" value={steps} disabled={busy} onChange={event=>setSteps(Number(event.target.value))}>{Array.from({length:tool?19:20},(_,i)=>i+(tool?2:1)).map(n=><option key={n} value={n}>{n}</option>)}</select></label>
          <label>{t('Private context','السياق الخاص')}<select className="field-input" disabled={busy||tool!==null} value={context} onChange={event=>setContext(event.target.value as AgentContext)}><option value="none">{t('None','بدون')}</option><option value="memory">{t('Memory','الذاكرة')}</option><option value="knowledge">{t('Knowledge','المعرفة')}</option></select></label>
        </div>
        {tool&&<p className="knowledge-note">{t('Required tools use structured argument extraction. Private context is disabled for this mode.','الأداة المحددة تستخدم استخراج المعاملات المهيكلة. السياق الخاص غير متاح في هذا الوضع.')}</p>}
        <div className="knowledge-actions"><button className="control-button knowledge-primary" type="submit" disabled={busy||chatBusy||!goal.trim()||count>4000}>{busy?t('Running…','جارٍ التنفيذ…'):t('Run agent','تشغيل الوكيل')}</button>{busy&&<button className="control-button library-delete" type="button" onClick={()=>controller.current?.abort()}>{t('Stop viewing','إيقاف المتابعة')}</button>}</div>
      </form>
    </section>
    {(busy||id||error||final)&&<section className="knowledge-panel">
      <div className="knowledge-list-header"><h2>{t('Execution results','نتائج التنفيذ')}</h2>{final&&<span className={final.status==='completed'?'knowledge-success':'library-error'}>{statuses[final.status]} · {final.steps} {t('steps','خطوات')}</span>}</div>
      {id&&<p className="knowledge-note">{t('Request ID','معرّف الطلب')}: <bdi>{id}</bdi></p>}
      {results.map((result,index)=><article className="agent-result" key={result.call_id}><div className="memory-record-top"><strong>{index+1}. {names[result.tool_name]}</strong><span className={result.status==='success'?'knowledge-success':'library-error'}>{statuses[result.status]}</span></div>{result.output&&<><dl className="agent-result-fields">{resultFields(result,locale).map(field=><Fragment key={field.key}><dt>{field.label}</dt><dd><bdi dir="ltr">{field.value}</bdi></dd></Fragment>)}</dl><details className="agent-raw"><summary>{t('Raw JSON','بيانات JSON')}</summary><CopyButton text={JSON.stringify(result.output,null,2)} locale={locale}/><pre dir="ltr">{JSON.stringify(result.output,null,2)}</pre></details></>}{result.error&&<p className="library-error" dir="auto">{result.error}</p>}</article>)}
      {busy&&<p role="status" className="knowledge-note">{t('Waiting for the next validated event…','بانتظار الحدث التالي بعد التحقق…')}</p>}
      {final?.answer&&<div className="agent-answer"><div className="knowledge-list-header"><h3>{t('Final answer','الإجابة النهائية')}</h3><CopyButton text={final.answer} locale={locale}/></div>{repeatsToolResult(final)?<><p role="status">{t('Tool completed successfully. See the validated result above.','تم تنفيذ الأداة بنجاح. النتيجة المتحقق منها معروضة أعلاه.')}</p><details className="agent-raw"><summary>{t('Original answer','الإجابة الأصلية')}</summary><MessageContent text={final.answer} locale={locale}/></details></>:<MessageContent text={final.answer} locale={locale}/>}</div>}
      {final?.error&&<p role="alert" className="library-error" dir="auto">{final.error}</p>}
      {error&&<p role="alert" className="library-error">{error==='stopped'?t('Browser stopped viewing; backend execution may still finish.','توقفت المتابعة في المتصفح؛ قد يستمر التنفيذ في الخادم.'):error==='denied'?t('Request denied or invalid key.','تم رفض الطلب أو المفتاح غير صالح.'):error==='invalid'?t('Invalid task or unsupported context.','مهمة أو سياق غير صالح.'):error==='timeout'?t('Time limit reached; execution outcome is uncertain.','انتهت المهلة؛ نتيجة التنفيذ غير مؤكدة.'):t('Agent request or validation failed.','فشل طلب الوكيل أو التحقق من النتيجة.')}</p>}
    </section>}
  </section>
}

import {useEffect,useRef,useState} from 'react'
import {ApiClient} from '../../api/client'
import {providerReady} from '../../api/system'
import type {useSystemStatus} from './useSystemStatus'
import type {Locale} from '../../i18n/translations'

interface Props{
  locale:Locale;apiKey:string;system:ReturnType<typeof useSystemStatus>;onSettings:()=>void
  securityOnly?:boolean
}
export function SystemDashboard({locale,apiKey,system,onSettings,securityOnly=false}:Props){
  const t=(en:string,ar:string)=>locale==='ar'?ar:en
  const [checks,setChecks]=useState<{health:boolean;ready:boolean;ms:number}|null>(null)
  const [checking,setChecking]=useState(false)
  const probe=useRef<AbortController|null>(null)
  useEffect(()=>()=>probe.current?.abort(),[])
  async function check(){
    if(probe.current)return
    const controller=new AbortController();probe.current=controller
    const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(12000)])
    setChecking(true)
    const start=performance.now()
    try{
      const [health,ready]=await Promise.allSettled([
        new ApiClient().request('/health',signal).then(r=>r.json()).then(r=>r?.status==='ok'),
        providerReady(signal)
      ])
      if(!controller.signal.aborted)setChecks({health:health.status==='fulfilled'&&health.value,ready:ready.status==='fulfilled'&&ready.value,ms:Math.round(performance.now()-start)})
    }finally{probe.current=null;setChecking(false)}
    system.refresh()
  }
  const s=system.status
  return <section className="knowledge-workspace system-workspace">
    {!securityOnly&&<section className="knowledge-panel">
      <div className="knowledge-list-header"><h2>{t('System status','حالة النظام')}</h2><button className="control-button" type="button" disabled={checking||system.loading} onClick={()=>void check()}>{checking?t('Checking…','جارٍ الفحص…'):t('Run checks','تشغيل الفحص')}</button></div>
      <div className="system-cards">{[[t('Backend','الخادم'),checks?.health],[t('Provider readiness','جاهزية المزود'),checks?.ready],[t('Verified key','مفتاح متحقق منه'),Boolean(apiKey)]].map(([name,value])=><div className="knowledge-stat" key={String(name)}><span>{name}</span><strong className={value===false?'library-error':''}>{value===undefined?t('Not checked','لم يُفحص'):value?t('Ready','جاهز'):t('Unavailable','غير متاح')}</strong></div>)}</div>
      {checks&&<p className="knowledge-note">{t('Probe duration','مدة الفحص')}: {checks.ms} ms</p>}
    </section>}
    {!apiKey?<section className="knowledge-panel"><p>{t('Verify your key to view authenticated runtime metadata.','تحقق من المفتاح لعرض معلومات التشغيل المحمية.')}</p><button className="control-button" type="button" onClick={onSettings}>{t('Open Settings','فتح الإعدادات')}</button></section>:<>
      <section className="knowledge-panel"><div className="knowledge-list-header"><h2>{t('Runtime metadata','معلومات التشغيل')}</h2><button type="button" className="control-button" disabled={system.loading} onClick={system.refresh}>{t('Refresh','تحديث')}</button></div>
        {system.loading&&<p role="status">{t('Loading…','جارٍ التحميل…')}</p>}
        {system.failed&&<p role="alert" className="library-error">{t('Runtime metadata unavailable.','معلومات التشغيل غير متاحة.')}</p>}
        {s&&<dl className="system-details"><dt>{t('Connectivity policy state','حالة سياسة الاتصال')}</dt><dd>{s.connectivity}</dd><dt>{t('Memory service','خدمة الذاكرة')}</dt><dd>{s.memory_available?t('Configured','مهيأة'):t('Unavailable','غير متاحة')}</dd><dt>{t('Knowledge service','خدمة المعرفة')}</dt><dd>{s.knowledge_available?t('Configured','مهيأة'):t('Unavailable','غير متاحة')}</dd><dt>{t('Configured worker isolation','عزل العامل المهيأ')}</dt><dd>{s.agent_isolation}</dd><dt>{t('Cloud streaming','البث السحابي')}</dt><dd>{t('Unsupported','غير مدعوم')}</dd></dl>}
        {s&&<p className="knowledge-note">{t('Configured isolation does not prove the sandbox is working. Run the existing sandbox verification script separately.','إعداد العزل لا يثبت أن Sandbox يعمل. نفّذ سكربت اختبار العزل الحالي بصورة مستقلة.')}</p>}
      </section>
      {!securityOnly&&s&&<section className="knowledge-panel"><h2>{t('Registered models','النماذج المسجلة')}</h2>{!s.models.length&&<p className="knowledge-note">{t('No hybrid model registry available.','سجل النماذج الهجينة غير متاح.')}</p>}{s.models.map(m=><article key={m.model_id} className="model-row"><div className="memory-record-top"><strong dir="auto">{m.model_name}</strong><span>{m.location} · {m.enabled?t('Enabled','مفعّل'):t('Disabled','معطّل')}</span></div><small className="knowledge-note"><bdi>{m.model_id}</bdi> · <bdi>{m.provider}</bdi></small><dl className="system-details"><dt>{t('Observed health','الصحة المرصودة')}</dt><dd>{m.health}</dd><dt>{t('Context / output budget','ميزانية السياق / المخرجات')}</dt><dd>{m.context_window} / {m.max_output_tokens}</dd><dt>{t('Tracked requests','الطلبات المسجلة')}</dt><dd>{m.requests}</dd><dt>{t('Known input / output tokens','التوكنات المعروفة')}</dt><dd>{m.known_input_tokens} / {m.known_output_tokens}</dd><dt>{t('Requests with unknown usage','طلبات دون بيانات استهلاك')}</dt><dd>{m.unknown_usage_requests}</dd></dl><p className="knowledge-note" dir="ltr">{m.capabilities.join(' · ')}</p></article>)}<p className="knowledge-note">{t('Observed health and tracked usage are in-memory snapshots, not live probes or billing totals.','الصحة المرصودة والاستهلاك المسجل لقطات في الذاكرة وليست فحوصاً مباشرة أو إجمالي الفواتير.')}</p></section>}
    </>}
    {securityOnly&&<section className="knowledge-panel"><h2>{t('Privacy policy','سياسة الخصوصية')}</h2><dl className="system-details"><dt>{t('Default chat mode','وضع المحادثة الافتراضي')}</dt><dd>{t('Local','محلي')}</dd><dt>{t('Cloud processing','المعالجة السحابية')}</dt><dd>{t('Explicit consent, public data, new single-turn chat only','موافقة صريحة وبيانات عامة ومحادثة جديدة فقط')}</dd><dt>{t('Memory and knowledge','الذاكرة والمعرفة')}</dt><dd>{t('Local only, opt-in','محلي فقط، اختياري')}</dd><dt>{t('Agent execution','تنفيذ الوكلاء')}</dt><dd>{t('Approved read-only tools, local only','أدوات قراءة معتمدة، محلي فقط')}</dd><dt>{t('API key','مفتاح الخادم')}</dt><dd>{t('Browser session memory only','في ذاكرة جلسة المتصفح فقط')}</dd><dt>{t('Database encryption at rest','تشفير قاعدة البيانات عند التخزين')}</dt><dd>{t('Not implemented','غير مطبق')}</dd></dl><p className="knowledge-note">{t('Security rules are enforced by the backend; this page does not disable them or certify them. Sensitive-data detection is not exhaustive.','تُطبق القواعد في الخادم، ولا تسمح هذه الصفحة بتعطيلها أو اعتماد سلامتها. كشف البيانات الحساسة ليس شاملاً.')}</p></section>}
  </section>
}

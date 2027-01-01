import test from 'node:test'
import assert from 'node:assert/strict'
import {getSystemStatus,cloudConfigured,providerReady} from '../src/api/system.ts'
import {streamAgent} from '../src/api/agents.ts'
import {streamChat} from '../src/api/stream.ts'
import {sendCloudChat} from '../src/api/chat.ts'
globalThis.window={location:{origin:'http://localhost:5173'}}
const key='synthetic-key',id='02b66802-4d64-4cee-a9f1-de7559c8c453',call='12b66802-4d64-4cee-a9f1-de7559c8c453'
const options={goal:'Add 17 and 26.',maxSteps:2,tool:'add_numbers',context:'none'}
const model={model_id:'echo-dev',provider:'echo',model_name:'echo',location:'local',enabled:true,context_window:2048,max_output_tokens:256,capabilities:['text_generation','streaming'],health:'unknown',requests:0,known_input_tokens:0,known_output_tokens:0,unknown_usage_requests:0}
const status={models:[model],connectivity:'unknown',memory_available:true,knowledge_available:true,agent_isolation:'process',cloud_streaming:false}
const result={call_id:call,tool_name:'add_numbers',status:'success',output:{result:43},error:null}
const done={request_id:id,status:'completed',steps:2,tool_results:[result],answer:'{"result":43}',error:null}
const event=(name,data)=>'event: '+name+'\ndata: '+JSON.stringify(data)+'\n\n'
const started=event('started',{request_id:id}),toolEvent=event('tool_result',result),end=event('done',done)
const signal=()=>AbortSignal.timeout(1000)
const json=(v,headers={})=>new Response(JSON.stringify(v),{headers:{'content-type':'application/json',...headers}})
const sse=(v)=>new Response(v,{headers:{'content-type':'text/event-stream'}})
test('authenticated runtime metadata and readiness without bearer',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    if(url.pathname==='/ready'){assert.equal(opt.headers.has('Authorization'),false);return json({status:'ready'})}
    assert.equal(url.pathname,'/api/v1/system/status');assert.equal(opt.headers.get('Authorization'),'Bearer '+key);return json(status)
  })
  assert.deepEqual(await getSystemStatus(key),status)
  assert.equal(await providerReady(),true)
})
test('runtime metadata rejects malformed budgets, health and duplicates',async t=>{
  let value
  t.mock.method(globalThis,'fetch',async()=>json(value))
  for(const invalid of [{...status,models:[model,model]},{...status,models:[{...model,max_output_tokens:2048}]},{...status,models:[{...model,health:'great'}]},{...status,models:[{...model,unknown_usage_requests:1}]},{...status,cloud_streaming:true}]){
    value=invalid;await assert.rejects(getSystemStatus(key))
  }
})
test('cloud enabled only for configured enabled generation model and not offline',()=>{
  const cloud={...model,model_id:'cloud-test',location:'cloud'}
  assert.equal(cloudConfigured(null),false)
  assert.equal(cloudConfigured(status),false)
  assert.equal(cloudConfigured({...status,models:[cloud]}),true)
  assert.equal(cloudConfigured({...status,models:[{...cloud,enabled:false}]}),false)
  assert.equal(cloudConfigured({...status,models:[cloud],connectivity:'offline'}),false)
})
test('agent stream validates request and tool results',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/agents/run/stream');assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    assert.deepEqual(JSON.parse(opt.body),{goal:options.goal,max_steps:2,required_tool:'add_numbers',use_memory:false,use_rag:false})
    return sse(started+toolEvent+end)
  })
  const events=[]
  assert.deepEqual(await streamAgent(key,options,signal(),v=>events.push(v)),done)
  assert.deepEqual(events,[{type:'started',id},{type:'tool',result}])
})
test('agent accepts fragmented CRLF UTF-8 stream',async t=>{
  const bytes=new TextEncoder().encode((started+toolEvent+event('done',{...done,answer:'نتيجة 🌐 43'})).replaceAll('\n','\r\n'))
  t.mock.method(globalThis,'fetch',async()=>new Response(new ReadableStream({start(c){for(const b of bytes)c.enqueue(Uint8Array.of(b));c.close()}}),{headers:{'content-type':'text/event-stream'}}))
  assert.equal((await streamAgent(key,options,signal(),()=>{})).answer,'نتيجة 🌐 43')
})
test('agent invalid options fail before network',async t=>{
  let n=0;t.mock.method(globalThis,'fetch',async()=>{n++;return sse('')})
  for(const o of [{...options,tool:'shell'},{...options,maxSteps:1},{...options,maxSteps:21},{...options,context:'memory'},{...options,goal:' '},{...options,context:'both'}])await assert.rejects(streamAgent(key,o,signal(),()=>{}))
  assert.equal(n,0)
})
test('agent rejects missing start, done, wrong id, repeated tool and altered history',async t=>{
  let body
  t.mock.method(globalThis,'fetch',async()=>sse(body))
  for(const value of [toolEvent+end,started+toolEvent,started+toolEvent+event('done',{...done,request_id:call}),started+toolEvent+toolEvent+end,started+toolEvent+event('done',{...done,tool_results:[{...result,output:{result:44}}]}),started+event('other',{}),started+event('done',{...done,tool_results:[]})]){
    body=value;await assert.rejects(streamAgent(key,options,signal(),()=>{}))
  }
})
test('agent rejects unknown tool or malformed output before progress',async t=>{
  let body
  t.mock.method(globalThis,'fetch',async()=>sse(body))
  for(const changed of [{...result,tool_name:'shell'},{...result,output:{result:2.1}},{...result,output:{result:43,extra:'bad'}},{...result,error:'inconsistent'}]){
    body=started+event('tool_result',changed)+end;const seen=[]
    await assert.rejects(streamAgent(key,options,signal(),v=>seen.push(v)))
    assert.equal(seen.length,1)
  }
})
test('agent exact IPv6 address count display',async t=>{
  const network={...result,tool_name:'network_info',output:{network:'::/0',version:6,network_address:'::',prefix_length:0,netmask:'::',total_addresses:2**128}}
  const final={...done,tool_results:[network],answer:'IPv6'}
  t.mock.method(globalThis,'fetch',async()=>sse(started+event('tool_result',network)+event('done',final)))
  const response=await streamAgent(key,{...options,tool:'network_info'},signal(),()=>{})
  assert.equal(response.tool_results[0].output.total_addresses,(2n**128n).toString())
})
test('agent reports validated failure without fake answer',async t=>{
  const failed={request_id:id,status:'failed',steps:1,tool_results:[],answer:null,error:'Agent planning failed'}
  t.mock.method(globalThis,'fetch',async()=>sse(started+event('done',failed)))
  assert.deepEqual(await streamAgent(key,options,signal(),()=>{}),failed)
})
test('agent stream byte limit and security error',async t=>{
  let body='x'.repeat(1048577)
  t.mock.method(globalThis,'fetch',async()=>sse(body))
  await assert.rejects(streamAgent(key,options,signal(),()=>{}),/exceeds limit/)
  body=started+event('error',{code:'security_output_blocked'})
  await assert.rejects(streamAgent(key,options,signal(),()=>{}),/blocked/)
})
test('cloud requires explicit consent and sends no existing id or private context',async t=>{
  let n=0;t.mock.method(globalThis,'fetch',async(url,opt)=>{
    n++;assert.equal(url.pathname,'/api/v1/chat')
    assert.deepEqual(JSON.parse(opt.body),{message:'Explain DNS',conversation_id:null,mode:'cloud',allow_cloud:true,use_memory:false,use_rag:false,data_classification:'public'})
    return json({conversation_id:id,reply:'Public answer'},{'x-aql-location':'cloud','x-aql-model':'cloud-test'})
  })
  await assert.rejects(sendCloudChat(key,'Explain DNS',false,signal()))
  assert.equal(n,0)
  const answer=await sendCloudChat(key,'Explain DNS',true,signal())
  assert.equal(answer.location,'cloud');assert.equal(answer.reply,'Public answer');assert.equal(n,1)
})
test('cloud rejects wrong response location or private metadata',async t=>{
  let response=json({conversation_id:id,reply:'Public answer'},{'x-aql-location':'local'})
  t.mock.method(globalThis,'fetch',async()=>response)
  await assert.rejects(sendCloudChat(key,'Explain DNS',true,signal()),/location/)
  response=json({conversation_id:id,reply:'Public answer',citations:[]},{'x-aql-location':'cloud'})
  await assert.rejects(sendCloudChat(key,'Explain DNS',true,signal()),/Invalid cloud/)
})
test('auto streaming stays local; private contexts force local; cloud streaming rejected',async t=>{
  let mode='auto',calls=0
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    calls++;const payload=JSON.parse(opt.body)
    assert.equal(payload.mode,mode);assert.equal(payload.allow_cloud,false);assert.equal(payload.data_classification,'unknown')
    return sse(event('delta',{text:'Local'})+event('done',{conversation_id:id}))
  })
  await streamChat(key,'DNS',id,signal(),()=>{},false,false,'auto')
  mode='local'
  await streamChat(key,'DNS',id,signal(),()=>{},false,true,'auto')
  await assert.rejects(streamChat(key,'DNS',id,signal(),()=>{},false,false,'cloud'))
  assert.equal(calls,2)
})

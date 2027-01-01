import test from 'node:test'
import assert from 'node:assert/strict'
import {createMemory,updateMemory,deleteMemory,listMemories,searchMemories} from '../src/api/memory.ts'
import {streamChat,StreamError} from '../src/api/stream.ts'
import {ApiError} from '../src/api/client.ts'
globalThis.window={location:{origin:'http://localhost:5173'}}
const key='synthetic-key', id='02b66802-4d64-4cee-a9f1-de7559c8c453', other='12b66802-4d64-4cee-a9f1-de7559c8c453'
const row={memory_id:id,kind:'note',content:'شبكة 🌐 Python',created_at:'2026-12-31T10:00:00Z',updated_at:'2026-12-31T10:00:00Z',source_conversation_id:null}
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'content-type':'application/json'}})
const event=(name,data)=>'event: '+name+'\ndata: '+JSON.stringify(data)+'\n\n'
const sse=text=>new Response(text,{headers:{'content-type':'text/event-stream'}})
test('memory list authenticates and filters fixed path',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/memories')
    assert.equal(url.search,'?limit=100&kind=note')
    assert.equal(opt.method,'GET')
    assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    assert.equal(opt.cache,'no-store')
    return json([row])
  })
  assert.deepEqual(await listMemories(key,'note'),[row])
})
test('memory list rejects malformed, duplicate and mismatched type',async t=>{
  let data
  t.mock.method(globalThis,'fetch',async()=>json(data))
  for(const invalid of [[row,row],[{...row,content:''}],[{...row,memory_id:'../x'}],[{...row,kind:'fact'}],[{...row,source_conversation_id:'invalid'}],[{...row,updated_at:'2025-01-01T00:00:00Z'}]]){
    data=invalid
    await assert.rejects(listMemories(key,'note'))
  }
})
test('memory search sends private query only in JSON POST',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/memories/search')
    assert.equal(url.search,'')
    assert.equal(opt.method,'POST')
    assert.deepEqual(JSON.parse(opt.body),{query:'شبكة',kind:'note',limit:10})
    return json([{memory:row,score:0.5}])
  })
  assert.deepEqual(await searchMemories(key,'شبكة','note'),[{memory:row,score:0.5}])
})
test('memory search rejects malformed scores and duplicate records',async t=>{
  let data
  t.mock.method(globalThis,'fetch',async()=>json(data))
  for(const invalid of [[{memory:row,score:2}],[{memory:row,score:'1'}],[{memory:row,score:-1}],[{memory:row,score:1},{memory:row,score:0.5}]]){
    data=invalid
    await assert.rejects(searchMemories(key,'Python'))
  }
})
test('create memory uses explicit confirmation and checks response',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/memories')
    assert.equal(opt.method,'POST')
    assert.deepEqual(JSON.parse(opt.body),{content:row.content,kind:'note',confirmed:true})
    return json(row,201)
  })
  assert.deepEqual(await createMemory(key,row.content,'note',true),row)
})
test('update and delete memory use authenticated exact path and confirmation',async t=>{
  let n=0
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/memories/'+id)
    assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    n++
    if(n===1){
      assert.equal(opt.method,'PATCH')
      assert.deepEqual(JSON.parse(opt.body),{content:'Updated',kind:'fact',confirmed:true})
      return json({...row,content:'Updated',kind:'fact'})
    }
    assert.equal(opt.method,'DELETE')
    assert.deepEqual(JSON.parse(opt.body),{confirmed:true})
    return new Response(null,{status:204})
  })
  assert.equal((await updateMemory(key,id,'Updated','fact',true)).kind,'fact')
  await deleteMemory(key,id,true)
  assert.equal(n,2)
})
test('unconfirmed or invalid requests never fetch',async t=>{
  let n=0
  t.mock.method(globalThis,'fetch',async()=>{n++;return json(row)})
  await assert.rejects(createMemory(key,row.content,'note',false))
  await assert.rejects(createMemory(key,row.content,'note','true'))
  await assert.rejects(createMemory(key,' '.repeat(12),'note',true))
  await assert.rejects(createMemory(key,'x'.repeat(2001),'note',true))
  await assert.rejects(createMemory(key,row.content,'other',true))
  await assert.rejects(updateMemory(key,id,row.content,'note',false))
  await assert.rejects(updateMemory(key,'../x',row.content,'note',true))
  await assert.rejects(deleteMemory(key,id,false))
  await assert.rejects(deleteMemory(key,'../x',true))
  await assert.rejects(listMemories('',undefined))
  await assert.rejects(listMemories(key,'../x'))
  await assert.rejects(searchMemories(key,' '))
  assert.equal(n,0)
})
test('mutation responses reject content or ID mismatch',async t=>{
  let response=json({...row,content:'wrong'},201)
  t.mock.method(globalThis,'fetch',async()=>response)
  await assert.rejects(createMemory(key,row.content,'note',true),/mismatch/)
  response=json({...row,memory_id:other})
  await assert.rejects(updateMemory(key,id,row.content,'note',true),/mismatch/)
  response=json(row)
  await assert.rejects(deleteMemory(key,id,true),/status/)
})
test('memory authentication rejection has no response body in error',async t=>{
  t.mock.method(globalThis,'fetch',async()=>json({detail:'secret-content'},401))
  await assert.rejects(listMemories(key),e=>e instanceof ApiError&&e.status===401&&!e.message.includes('secret-content'))
})
test('memory stream stays local and opt-in; no implicit RAG',async t=>{
  let expected=true
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    const p=JSON.parse(opt.body)
    assert.equal(p.use_memory,expected)
    assert.equal(p.use_rag,false)
    assert.equal(p.mode,'local')
    assert.equal(p.allow_cloud,false)
    return sse(event('delta',{text:'Python'})+event('done',{conversation_id:id}))
  })
  const shown=[]
  const res=await streamChat(key,'Which language?',id,AbortSignal.timeout(1000),v=>shown.push(v),false,true)
  assert.equal(res.reply,'Python')
  assert.deepEqual(shown,['Python'])
  expected=false
  await streamChat(key,'Which language?',id,AbortSignal.timeout(1000),()=>{})
})
test('combined memory and RAG fails before network',async t=>{
  let n=0
  t.mock.method(globalThis,'fetch',async()=>{n++;return json(row)})
  await assert.rejects(streamChat(key,'question',id,AbortSignal.timeout(1000),()=>{},true,true),/Conflicting/)
  await assert.rejects(streamChat(key,'question',id,AbortSignal.timeout(1000),()=>{},false,'true'),/Conflicting/)
  assert.equal(n,0)
})
test('invalid citation error retains exact allowed code',async t=>{
  t.mock.method(globalThis,'fetch',async()=>sse(event('error',{code:'invalid_citations'})))
  await assert.rejects(streamChat(key,'question',id,AbortSignal.timeout(1000),()=>{},true),e=>e instanceof StreamError&&e.code==='invalid_citations')
})

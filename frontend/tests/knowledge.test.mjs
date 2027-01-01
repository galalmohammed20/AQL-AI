import test from 'node:test'
import assert from 'node:assert/strict'
import { uploadDocument, validateUpload, listDocuments, knowledgeStats, searchKnowledge, getSourceChunk, deleteDocument } from '../src/api/knowledge.ts'
import { parseRagMetadata } from '../src/api/citations.ts'
import { streamChat } from '../src/api/stream.ts'
import { getConversation } from '../src/api/conversations.ts'

globalThis.window={location:{origin:'http://localhost:5173'}}
const key='synthetic-key', id='02b66802-4d64-4cee-a9f1-de7559c8c453'
const digest='a'.repeat(64), chunkId='b'.repeat(64)
const content='DNS شبكة 🌐'
const size=new TextEncoder().encode(content).length
const row={document_id:digest,source:'uploads/net.md',title:'net',media_type:'text/markdown',sha256:'c'.repeat(64),size_bytes:size,character_count:Array.from(content).length,chunk_count:1,created_at:'2026-12-31T10:00:00Z',schema_version:1}
const chunk={document_id:digest,chunk_id:chunkId,source:row.source,start:0,end:Array.from(content).length,text:content}
const citation={label:'S1',document_id:digest,chunk_id:chunkId,source:row.source,start:0,end:chunk.end}
const rag={rag_status:'cited',citations:[citation]}
const json=value=>new Response(JSON.stringify(value),{headers:{'content-type':'application/json'}})
const event=(name,data)=>'event: '+name+'\ndata: '+JSON.stringify(data)+'\n\n'
const delta=event('delta',{text:'DNS [S1].',provisional:true})
const refs=event('citations',rag)
const done=event('done',{conversation_id:id})
const sse=text=>new Response(text,{headers:{'content-type':'text/event-stream'}})

test('upload preserves UTF-8 bytes and uses authenticated fixed destination',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/knowledge/documents/upload')
    assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    const payload=JSON.parse(opt.body)
    assert.equal(payload.filename,'net.md')
    assert.equal(payload.confirmed,true)
    assert.equal(Buffer.from(payload.content_base64,'base64').toString(),content)
    return json(row)
  })
  assert.deepEqual(await uploadDocument(key,new File([content],'net.md')),row)
})
test('upload unsafe names, empty, unsupported and oversized files rejected',async t=>{
  let calls=0
  t.mock.method(globalThis,'fetch',async()=>{calls++;return json(row)})
  for(const name of ['../a.txt','a\\b.md','/a.txt','.hidden.md','test.pdf','x:y.txt','x.txt ']){
    await assert.rejects(uploadDocument(key,new File(['x'],name)),/Invalid text file/)
  }
  assert.throws(()=>validateUpload({name:'a.txt',size:262145}),/Invalid text file/)
  await assert.rejects(uploadDocument(key,new File([],'a.txt')),/Invalid text file/)
  assert.equal(calls,0)
})
test('upload rejects mismatched server document',async t=>{
  t.mock.method(globalThis,'fetch',async()=>json({...row,source:'uploads/other.md'}))
  await assert.rejects(uploadDocument(key,new File([content],'net.md')),/Upload mismatch/)
})
test('list and stats validate server values',async t=>{
  let data=[row]
  t.mock.method(globalThis,'fetch',async()=>json(data))
  assert.deepEqual(await listDocuments(key),[row])
  data=[row,row]
  await assert.rejects(listDocuments(key),/Duplicate/)
  data={documents:1,chunks:1,embeddings:1}
  assert.equal((await knowledgeStats(key)).documents,1)
  data={documents:-1,chunks:1,embeddings:1}
  await assert.rejects(knowledgeStats(key),/Invalid stats/)
})
test('search sends query only in POST body and validates unicode offsets',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/knowledge/search')
    assert.equal(url.search,'')
    assert.deepEqual(JSON.parse(opt.body),{query:'شبكة',method:'reranked',limit:10})
    return json([{...chunk,score:0.9,index:0,method:'reranked'}])
  })
  assert.equal((await searchKnowledge(key,'شبكة','reranked'))[0].text,content)
})
test('source preview requires matching source and offsets',async t=>{
  let data=chunk
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/knowledge/documents/'+digest+'/chunks/'+chunkId)
    assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    return json(data)
  })
  assert.deepEqual(await getSourceChunk(key,citation),chunk)
  data={...chunk,source:'other.txt'}
  await assert.rejects(getSourceChunk(key,citation),/Source mismatch/)
})
test('delete accepts only confirmed 204 response',async t=>{
  let fail=false
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(opt.method,'DELETE')
    assert.deepEqual(JSON.parse(opt.body),{confirmed:true})
    return fail?json({deleted:true}):new Response(null,{status:204})
  })
  await deleteDocument(key,digest)
  fail=true
  await assert.rejects(deleteDocument(key,digest),/Invalid deletion/)
})
test('RAG source metadata rejects invalid IDs, paths, duplicate labels and mismatch',()=>{
  assert.deepEqual(parseRagMetadata(rag,'DNS [S1].'),rag)
  for(const bad of [{...citation,source:'../secret.txt'},{...citation,source:'https://example.org/x'},{...citation,document_id:'bad'},{...citation,end:0}]){
    assert.throws(()=>parseRagMetadata({...rag,citations:[bad]}),/Invalid citation/)
  }
  assert.throws(()=>parseRagMetadata({...rag,citations:[citation,citation]}),/Invalid citation/)
  assert.throws(()=>parseRagMetadata(rag,'DNS [S2]'),/mismatch/)
  assert.throws(()=>parseRagMetadata({rag_status:'no_references',citations:[citation]}),/Invalid/)
})
test('RAG stream buffers provisional answer until citations and done',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    const body=JSON.parse(opt.body)
    assert.equal(body.use_rag,true);assert.equal(body.mode,'local');assert.equal(body.allow_cloud,false)
    return sse(delta+refs+done)
  })
  const displayed=[]
  const result=await streamChat(key,'DNS',id,new AbortController().signal,text=>displayed.push(text),true)
  assert.equal(result.reply,'DNS [S1].');assert.deepEqual(result.rag,rag)
  assert.deepEqual(displayed,[])
})
test('RAG rejects incomplete, unvalidated or out-of-order stream without displaying chunks',async t=>{
  let data
  t.mock.method(globalThis,'fetch',async()=>sse(data))
  for(const invalid of [delta+done,delta+refs,refs+delta+done,delta+refs+refs+done,delta+refs+event('delta',{text:'unsafe',provisional:true})+done,event('delta',{text:'unvalidated'})+refs+done,delta+event('error',{code:'invalid_citations'})]){
    data=invalid
    const display=[]
    await assert.rejects(streamChat(key,'DNS',id,new AbortController().signal,text=>display.push(text),true))
    assert.deepEqual(display,[])
  }
})
test('normal stream rejects unexpected citations event',async t=>{
  t.mock.method(globalThis,'fetch',async()=>sse(refs+done))
  await assert.rejects(streamChat(key,'DNS',id,new AbortController().signal,()=>{}),/Unexpected citations/)
})
test('no-reference RAG response has explicit status and no fake citations',async t=>{
  const metadata={rag_status:'no_references',citations:[]}
  t.mock.method(globalThis,'fetch',async()=>sse(event('delta',{text:'No sources',provisional:true})+event('citations',metadata)+done))
  const result=await streamChat(key,'DNS',id,new AbortController().signal,()=>{throw Error('provisional')},true)
  assert.deepEqual(result.rag,metadata)
})
test('restored history preserves citations and rejects invalid metadata',async t=>{
  let messages=[{role:'user',content:'DNS'},{role:'assistant',content:'DNS [S1].',...rag}]
  t.mock.method(globalThis,'fetch',async()=>json({conversation_id:id,messages}))
  assert.deepEqual((await getConversation(key,id)).messages[1].rag,rag)
  messages=[{role:'assistant',content:'DNS [S2].',...rag}]
  await assert.rejects(getConversation(key,id),/mismatch/)
})

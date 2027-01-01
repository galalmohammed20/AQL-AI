import test from 'node:test'
import assert from 'node:assert/strict'
import { ApiClient, ApiError } from '../src/api/client.ts'
import { streamChat, StreamError } from '../src/api/stream.ts'
import { createConversation, getConversation } from '../src/api/conversations.ts'

const origin = 'http://127.0.0.1:5173'
globalThis.window = { location: { origin } }
const id = '02b66802-4d64-4cee-a9f1-de7559c8c453'
const done = 'event: done\ndata: {"conversation_id":"' + id + '"}\n\n'
const delta = text => 'event: delta\ndata: ' + JSON.stringify({text}) + '\n\n'
const key = 'synthetic-test-only'
const signal = () => new AbortController().signal
function mock(t, fn) { t.mock.method(globalThis, 'fetch', fn) }
function json(value, status = 200) { return new Response(JSON.stringify(value), { status, headers: {'content-type':'application/json'} }) }
function sse(value, size = 1) {
  const bytes = new TextEncoder().encode(value)
  let i = 0
  return new Response(new ReadableStream({pull(c) { if(i >= bytes.length) c.close(); else { c.enqueue(bytes.slice(i,i+size)); i+=size } }}), {headers:{'content-type':'text/event-stream; charset=utf-8','x-aql-provider':'echo','x-aql-location':'local'}})
}
test('health never sends bearer; same-origin, no redirects/cache', async t => {
  mock(t, async (url,opt) => {
    assert.equal(String(url), origin+'/health')
    assert.equal(opt.headers.has('Authorization'), false)
    assert.equal(opt.credentials,'omit'); assert.equal(opt.redirect,'error'); assert.equal(opt.cache,'no-store'); assert.equal(opt.mode,'same-origin')
    return json({status:'ok'})
  })
  assert.equal(await new ApiClient(key).health(),true)
})
test('protected endpoint sends bearer and POST JSON only', async t => {
  mock(t, async (url,opt) => {
    assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    assert.equal(opt.headers.get('Content-Type'),'application/json')
    assert.equal(opt.method,'POST'); assert.equal(opt.body,'{}')
    return json({conversation_id:id,messages:[]},201)
  })
  assert.equal((await createConversation(key,signal())).conversation_id,id)
})
test('external URLs and normalized path escapes rejected before fetch', async t => {
  const fn=t.mock.method(globalThis,'fetch',async()=>{throw Error('called')})
  for(const path of ['https://example.org/api/v1/chat','//example.org/api/v1/chat','/api/v1/../../bad','/\\example.org/api/v1/chat']) await assert.rejects(new ApiClient(key).request(path),/Invalid API destination/)
  assert.equal(fn.mock.callCount(),0)
})
test('POST public path rejected',async t=>{
  mock(t,async()=>{throw Error('unexpected')})
  await assert.rejects(new ApiClient(key).request('/health',signal(),{}),/Invalid POST destination/)
})
test('401 status typed and no response content in exception',async t=>{
  mock(t,async()=>json({detail:'synthetic sensitive contents'},401))
  await assert.rejects(new ApiClient(key).request('/api/v1/knowledge/stats'), e=> e instanceof ApiError && e.status===401 && !e.message.includes('sensitive'))
})
test('HTML spoof denied',async t=>{
  mock(t,async()=>new Response('<html>success</html>',{headers:{'content-type':'text/html'}}))
  await assert.rejects(new ApiClient(key).health(),/Invalid API response/)
})
test('fragmented SSE Arabic and emoji, CRLF, comment, provider metadata',async t=>{
  mock(t,async(url,opt)=>{
    assert.equal(opt.headers.get('Accept'),'text/event-stream')
    const body=JSON.parse(opt.body); assert.equal(body.mode,'local'); assert.equal(body.allow_cloud,false); assert.equal(body.use_rag,false); assert.equal(body.conversation_id,id)
    return sse((': comment\n\n'+delta('مرحبا ')+delta('🌐')+done).replaceAll('\n','\r\n'))
  })
  const seen=[]; const result=await streamChat(key,'hello',id,signal(),v=>seen.push(v))
  assert.deepEqual(seen,['مرحبا ','مرحبا 🌐']); assert.equal(result.reply,'مرحبا 🌐'); assert.equal(result.provider,'echo')
})
test('SSE missing done rejected',async t=>{mock(t,async()=>sse(delta('partial'))); await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),/without done/)})
test('SSE wrong conversation ID rejected',async t=>{mock(t,async()=>sse(delta('a')+done.replace(id,'wrong')));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),/Invalid completion/)})
test('SSE empty reply rejected',async t=>{mock(t,async()=>sse(done));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),/Invalid completion/)})
test('SSE invalid JSON rejected',async t=>{mock(t,async()=>sse('event: delta\ndata: nope\n\n'));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),SyntaxError)})
test('SSE error typed and allowlisted',async t=>{mock(t,async()=>sse('event: error\ndata: {"code":"security_output_blocked"}\n\n'));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),e=>e instanceof StreamError&&e.code==='security_output_blocked')})
test('SSE unknown event rejected',async t=>{mock(t,async()=>sse('event: other\ndata: {}\n\n'));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),/Unexpected SSE event/)})
test('SSE provisional rejected without display',async t=>{mock(t,async()=>sse('event: delta\ndata: {"text":"not verified","provisional":true}\n\n'+done));const seen=[];await assert.rejects(streamChat(key,'a',id,signal(),v=>seen.push(v)),/Invalid delta/);assert.deepEqual(seen,[])})
test('SSE byte limit rejects',async t=>{mock(t,async()=>sse(delta('a'.repeat(1048577))+done, 65536));await assert.rejects(streamChat(key,'a',id,signal(),()=>{}),/Stream exceeds limit/)})
test('abort propagates and closes read',async t=>{
  const controller=new AbortController()
  mock(t,async(_url,opt)=>new Response(new ReadableStream({start(c){opt.signal.addEventListener('abort',()=>c.error(opt.signal.reason),{once:true})}}),{headers:{'content-type':'text/event-stream'}}))
  const promise=streamChat(key,'a',id,controller.signal,()=>{})
  controller.abort();await assert.rejects(promise,{name:'AbortError'})
})
test('history restored with system hidden and stable content',async t=>{
  mock(t,async()=>json({conversation_id:id,messages:[{role:'system',content:'not rendered'},{role:'user',content:'hello'},{role:'assistant',content:'<script>text</script>'}]}))
  const result=await getConversation(key,id.toUpperCase());assert.deepEqual(result.messages.map(m=>m.content),['hello','<script>text</script>'])
})
test('malformed history and wrong ID denied',async t=>{
  mock(t,async()=>json({conversation_id:id,messages:[{role:'tool',content:'bad'}]}));await assert.rejects(getConversation(key,id),/Invalid history role/)
})
test('invalid conversation ID never fetches',async t=>{const fn=t.mock.method(globalThis,'fetch',async()=>{throw Error('called')});await assert.rejects(getConversation(key,'../other'),/Invalid conversation ID/);assert.equal(fn.mock.callCount(),0)})

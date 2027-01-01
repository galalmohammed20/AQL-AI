import test from 'node:test'
import assert from 'node:assert/strict'
import { listConversations, updateConversation, deleteConversation } from '../src/api/catalog.ts'
import { getConversation } from '../src/api/conversations.ts'
import { ApiClient } from '../src/api/client.ts'

globalThis.window = {location:{origin:'http://localhost:5173'}}
const id = '02b66802-4d64-4cee-a9f1-de7559c8c453'
const key = 'synthetic-key'
const row = { conversation_id:id, title:'DNS شبكة', pinned:false, created_at:'2026-12-30T12:00:00Z',updated_at:'2026-12-30T13:00:00Z' }
const response = value => new Response(JSON.stringify(value),{headers:{'content-type':'application/json'}})
const list = {items:[row],has_more:false,last_conversation_id:id}

test('authenticated paginated catalog GET', async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/conversations')
    assert.equal(url.searchParams.get('offset'),'50')
    assert.equal(opt.method,'GET'); assert.equal(opt.headers.get('Authorization'),'Bearer '+key)
    assert.equal(opt.cache,'no-store'); assert.equal(opt.redirect,'error')
    return response(list)
  })
  assert.deepEqual(await listConversations(key,'',50),list)
})
test('search is private POST JSON, not a query parameter',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/conversations/search'); assert.equal(url.search,'')
    assert.equal(opt.method,'POST'); assert.deepEqual(JSON.parse(opt.body),{query:'DNS & شبكة',offset:0,limit:50})
    return response(list)
  })
  assert.deepEqual(await listConversations(key,'DNS & شبكة'),list)
})
test('rename and pin use PATCH with correct identifier', async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/conversations/'+id); assert.equal(opt.method,'PATCH')
    assert.deepEqual(JSON.parse(opt.body),{title:'Renamed',pinned:true})
    return response({...row,title:'Renamed',pinned:true})
  })
  assert.equal((await updateConversation(key,id,{title:'Renamed',pinned:true})).pinned,true)
})
test('delete requires explicit JSON confirmation',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/conversations/'+id); assert.equal(opt.method,'DELETE')
    assert.deepEqual(JSON.parse(opt.body),{confirmed:true}); return response({deleted:true})
  })
  await deleteConversation(key,id)
})
test('catalog rejects malformed and duplicate rows',async t=>{
  let data = {...list,items:[{...row,pinned:'false'}]}
  t.mock.method(globalThis,'fetch',async()=>response(data))
  await assert.rejects(listConversations(key),/Invalid/)
  data={...list,items:[row,row]}
  await assert.rejects(listConversations(key),/Invalid/)
  data={...list,has_more:true}
  await assert.rejects(listConversations(key),/Invalid/)
})
test('mutation mismatches and deletion spoof rejected',async t=>{
  let data = {...row,conversation_id:'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'}
  t.mock.method(globalThis,'fetch',async()=>response(data))
  await assert.rejects(updateConversation(key,id,{pinned:true}),/mismatch/)
  data={deleted:false}
  await assert.rejects(deleteConversation(key,id),/Invalid deletion/)
})
test('unsafe identifiers and public mutations never fetch',async t=>{
  const fn=t.mock.method(globalThis,'fetch',async()=>{throw Error('unexpected')})
  await assert.rejects(deleteConversation(key,'../health'),/Invalid/)
  await assert.rejects(updateConversation(key,'bad',{title:'x'}),/Invalid/)
  await assert.rejects(new ApiClient(key).request('/health',undefined,{},'application/json','DELETE'),/Invalid/)
  assert.equal(fn.mock.callCount(),0)
})
test('explicit open records selection through authenticated POST',async t=>{
  t.mock.method(globalThis,'fetch',async(url,opt)=>{
    assert.equal(url.pathname,'/api/v1/conversations/'+id+'/open')
    assert.equal(opt.method,'POST')
    return response({conversation_id:id,messages:[]})
  })
  assert.deepEqual(await getConversation(key,id,true),{conversation_id:id,messages:[]})
})

import assert from 'node:assert/strict'
import { ApiClient, ApiError } from '../src/api/client.ts'
import { createConversation, getConversation } from '../src/api/conversations.ts'
import { streamChat } from '../src/api/stream.ts'
const origin=process.env.AQL_TEST_ORIGIN
const key=process.env.AQL_TEST_KEY
assert.ok(origin && key, 'Test runner must supply a temporary backend')
globalThis.window={location:{origin}}
const api=new ApiClient(key)
assert.equal(await api.health(),true)
console.log('PASS health')
await assert.rejects(new ApiClient().verifyKey(),e=>e instanceof ApiError && e.status===401)
await assert.rejects(new ApiClient('incorrect-synthetic-key').verifyKey(),e=>e instanceof ApiError && e.status===401)
assert.equal(await api.verifyKey(),true)
console.log('PASS missing/wrong/correct bearer')
const {conversation_id:id,messages}=await createConversation(key,AbortSignal.timeout(10000))
assert.deepEqual(messages,[])
console.log('PASS create SQLite conversation')
const received=[]
const answer=await streamChat(key,'Hello AQL AI',id,AbortSignal.timeout(15000),part=>received.push(part))
assert.equal(answer.reply,'Echo: Hello AQL AI')
assert.equal(received.at(-1),answer.reply)
console.log('PASS real FastAPI SSE delta/done')
const second=await streamChat(key,'مرحبا',id,AbortSignal.timeout(15000),()=>{})
assert.equal(second.reply,'Echo: مرحبا')
const history=await getConversation(key,id)
assert.deepEqual(history.messages.map(m=>[m.role,m.content]),[['user','Hello AQL AI'],['assistant','Echo: Hello AQL AI'],['user','مرحبا'],['assistant','Echo: مرحبا']])
console.log('PASS Arabic and persisted multi-turn transcript')
const created=await createConversation(key,AbortSignal.timeout(10000))
assert.notEqual(created.conversation_id,id)
assert.deepEqual((await getConversation(key,created.conversation_id)).messages,[])
console.log('PASS isolated new chat')
await assert.rejects(getConversation(key,'00000000-0000-0000-0000-000000000000'),e=>e instanceof ApiError && e.status===404)
console.log('PASS unknown conversation 404')
console.log('LIVE ECHO INTEGRATION PASSED (7 groups)')

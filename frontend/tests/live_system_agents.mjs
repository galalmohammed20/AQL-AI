import assert from 'node:assert/strict'
import {ApiClient,ApiError} from '../src/api/client.ts'
import {getSystemStatus,cloudConfigured,providerReady} from '../src/api/system.ts'
import {streamAgent} from '../src/api/agents.ts'
import {streamChat} from '../src/api/stream.ts'
import {sendCloudChat} from '../src/api/chat.ts'
import {createConversation,getConversation} from '../src/api/conversations.ts'

const {AQL_TEST_ORIGIN:origin,AQL_TEST_KEY:key}=process.env
assert.ok(origin&&key)
globalThis.window={location:{origin}}
const signal=()=>AbortSignal.timeout(120000)
const client=new ApiClient(key)
assert.equal(await client.health(),true)
assert.equal(await providerReady(),true)
await assert.rejects(getSystemStatus('wrong'),e=>e instanceof ApiError&&e.status===401)
const status=await getSystemStatus(key)
assert.ok(status.models.some(m=>m.location==='local'))
assert.equal(cloudConfigured(status),true)
assert.equal(status.cloud_streaming,false)
console.log('PASS authenticated runtime metadata + health/readiness')
const addition={goal:'Add 17 and 26.',maxSteps:2,tool:'add_numbers',context:'none'}
await assert.rejects(streamAgent('wrong',addition,signal(),()=>{}),e=>e instanceof ApiError&&e.status===401)
const progress=[]
const sum=await streamAgent(key,addition,signal(),v=>progress.push(v))
assert.equal(sum.status,'completed')
assert.equal(sum.tool_results[0].output.result,43)
assert.equal(progress.length,2)
console.log('PASS calculator constrained tool + validated SSE')
const network=await streamAgent(key,{goal:'Analyze the network 192.0.2.20/24.',maxSteps:2,tool:'network_info',context:'none'},signal(),()=>{})
assert.equal(network.status,'completed')
assert.equal(network.tool_results[0].output.network,'192.0.2.0/24')
assert.equal(network.tool_results[0].output.total_addresses,'256')
console.log('PASS offline CIDR analysis')
await assert.rejects(streamAgent(key,{...addition,context:'memory'},signal(),()=>{}))
await assert.rejects(client.request('/api/v1/agents/run/stream',signal(),{goal:'Test',required_tool:'shell',max_steps:2,use_memory:false,use_rag:false},'text/event-stream'),e=>e instanceof ApiError&&e.status===422)
console.log('PASS unsupported tool and private context rejected')
const {conversation_id:id}=await createConversation(key,signal())
const local=await streamChat(key,'Reply OK.',id,signal(),()=>{},false,false,'auto')
assert.equal(local.location,'local')
assert.equal((await getConversation(key,id)).messages[0].content,'Reply OK.')
console.log('PASS Auto streaming remains local')
await assert.rejects(sendCloudChat(key,'Explain DNS publicly.',false,signal()))
const cloud=await sendCloudChat(key,'Explain DNS publicly.',true,signal())
assert.equal(cloud.location,'cloud')
assert.equal(cloud.reply,'Synthetic public answer')
assert.equal((await getConversation(key,cloud.conversation_id)).messages[0].content,'Explain DNS publicly.')
await assert.rejects(client.request('/api/v1/chat',signal(),{message:'Explain DNS',mode:'cloud',allow_cloud:true,data_classification:'public',conversation_id:cloud.conversation_id}),e=>e instanceof ApiError&&e.status===403)
await assert.rejects(client.request('/api/v1/chat',signal(),{message:'password=synthetic-secret',mode:'cloud',allow_cloud:true,data_classification:'public'}),e=>e instanceof ApiError&&e.status===403)
console.log('PASS cloud one-shot using MOCK provider; existing history and secret rejected')
const stats=await getSystemStatus(key)
const cloudStats=stats.models.find(m=>m.model_id==='cloud-test')
assert.equal(cloudStats.requests,1)
assert.equal(cloudStats.known_input_tokens,10)
assert.equal(cloudStats.known_output_tokens,5)
console.log('PASS tracked requests/tokens reflect actual runtime')
console.log('SYSTEM AND AGENTS INTEGRATION PASSED (7 groups)')

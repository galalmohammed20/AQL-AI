import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import vm from 'node:vm'
import {checkReadiness,readinessText} from '../src/features/workspace/readiness.ts'
import {chatStarters} from '../src/features/workspace/starters.ts'

test('readiness distinguishes success, unavailable and aborted probes', async()=>{
  const controller=new AbortController()
  assert.equal(await checkReadiness(async()=>true,controller.signal),'ready')
  assert.equal(await checkReadiness(async()=>false,controller.signal),'unavailable')
  assert.equal(await checkReadiness(async()=>{throw Error('offline')},controller.signal),'unavailable')
  controller.abort()
  assert.equal(await checkReadiness(async()=>assert.fail('aborted probe called'),controller.signal),'checking')
  assert.match(readinessText('ready','ar'),/جاهز/)
})
test('in-flight cancellation is not reported as backend failure',async()=>{
  const controller=new AbortController()
  const pending=checkReadiness(signal=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason),{once:true})),controller.signal)
  controller.abort()
  assert.equal(await pending,'checking')
})
test('four unique starters per language, no implicit send',()=>{
  for(const locale of ['en','ar']){
    const starters=chatStarters(locale)
    assert.equal(starters.length,4)
    assert.equal(new Set(starters.map(s=>s.id)).size,4)
    assert.ok(starters.every(s=>s.title&&s.prompt&&s.symbol))
  }
  assert.equal(chatStarters('en')[0].prompt,'Explain DNS in three points.')
})
const worker=readFileSync(new URL('../public/aql-sw.js',import.meta.url),'utf8')
function harness(fetch){
  let listener
  vm.runInNewContext(worker,{self:{location:{origin:'https://localhost'},addEventListener(name,fn){assert.equal(name,'fetch');listener=fn}},URL,Response,fetch})
  return (url,method='GET',mode='navigate',headers={})=>{
    let reply
    listener({request:{url,method,mode,headers:new Headers(headers)},respondWith(p){reply=p}})
    return reply
  }
}
test('worker bypasses API, readiness, SSE, mutations, external and authenticated requests',()=>{
  const dispatch=harness(()=>assert.fail('unexpected fetch'))
  for(const path of ['/api/v1/chat','/api/v1/chat/stream','/api/v1/memories','/ready','/health','/assets/app.js','/?q=private'])
    assert.equal(dispatch('https://localhost'+path),undefined)
  assert.equal(dispatch('https://localhost/','POST'),undefined)
  assert.equal(dispatch('https://localhost/','GET','cors'),undefined)
  assert.equal(dispatch('https://other.example/'),undefined)
  assert.equal(dispatch('https://localhost/','GET','navigate',{Authorization:'Bearer synthetic'}),undefined)
})
test('worker uses network without storing the navigation',async()=>{
  const dispatch=harness(async(_,options)=>{assert.equal(options.cache,'no-store');return new Response('live')})
  assert.equal(await (await dispatch('https://localhost/')).text(),'live')
})
test('offline navigation has static bilingual 503 and restrictive headers',async()=>{
  const dispatch=harness(async()=>{throw Error('private exception')})
  const response=await dispatch('https://localhost/')
  assert.equal(response.status,503)
  assert.equal(response.headers.get('cache-control'),'no-store')
  assert.match(response.headers.get('content-security-policy'),/default-src 'none'/)
  const html=await response.text()
  assert.match(html,/Retry/)
  assert.match(html,/الخادم غير متاح/)
  assert.doesNotMatch(html,/private exception/)
})
test('manifest scope and supplied PNG dimensions are consistent',()=>{
  const manifest=JSON.parse(readFileSync(new URL('../public/manifest.webmanifest',import.meta.url),'utf8'))
  assert.equal(manifest.scope,'/')
  assert.equal(manifest.start_url,'/')
  assert.equal(manifest.display,'standalone')
  for(const icon of manifest.icons){
    const file=readFileSync(new URL('../public'+icon.src,import.meta.url))
    assert.equal(file.readUInt32BE(16),Number(icon.sizes.split('x')[0]))
    assert.equal(file.readUInt32BE(20),Number(icon.sizes.split('x')[1]))
  }
})

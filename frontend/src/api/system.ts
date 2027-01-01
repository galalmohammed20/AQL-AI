import { ApiClient } from './client.ts'

export interface ModelStatus {
  model_id:string; provider:string; model_name:string; location:'local'|'cloud'; enabled:boolean
  context_window:number; max_output_tokens:number; capabilities:string[]
  health:'unknown'|'healthy'|'degraded'|'unavailable'
  requests:number; known_input_tokens:number; known_output_tokens:number; unknown_usage_requests:number
}
export interface SystemStatus {
  models:ModelStatus[]
  connectivity:'online'|'offline'|'unknown'
  memory_available:boolean; knowledge_available:boolean
  agent_isolation:'process'|'bubblewrap'|'unsupported'
  cloud_streaming:false
}
function object(value:unknown):Record<string,unknown>{
  if(typeof value!=='object'||value===null||Array.isArray(value))throw Error('Invalid system status')
  return value as Record<string,unknown>
}
function integer(value:unknown):value is number{return typeof value==='number'&&Number.isSafeInteger(value)&&value>=0}
function ident(value:unknown):value is string{return typeof value==='string'&&/^[a-z0-9][a-z0-9._-]{0,63}$/.test(value)}
function model(value:unknown):ModelStatus{
  const m=object(value)
  if(!ident(m.model_id)||!ident(m.provider)||typeof m.model_name!=='string'||!m.model_name.trim()||m.model_name.length>256||
    (m.location!=='local'&&m.location!=='cloud')||typeof m.enabled!=='boolean'||
    !integer(m.context_window)||m.context_window<2||!integer(m.max_output_tokens)||m.max_output_tokens<1||m.max_output_tokens>=m.context_window||
    !Array.isArray(m.capabilities)||m.capabilities.length>20||!m.capabilities.every(ident)||
    (m.health!=='unknown'&&m.health!=='healthy'&&m.health!=='degraded'&&m.health!=='unavailable')||
    !integer(m.requests)||!integer(m.known_input_tokens)||!integer(m.known_output_tokens)||!integer(m.unknown_usage_requests)||m.unknown_usage_requests>m.requests)throw Error('Invalid model status')
  return {model_id:m.model_id,provider:m.provider,model_name:m.model_name,location:m.location,enabled:m.enabled,
    context_window:m.context_window,max_output_tokens:m.max_output_tokens,capabilities:m.capabilities,health:m.health,
    requests:m.requests,known_input_tokens:m.known_input_tokens,known_output_tokens:m.known_output_tokens,unknown_usage_requests:m.unknown_usage_requests}
}
export async function getSystemStatus(key:string,signal?:AbortSignal):Promise<SystemStatus>{
  if(!key.trim())throw Error('Missing API key')
  const response=await new ApiClient(key).request('/api/v1/system/status',signal??AbortSignal.timeout(10000))
  const s=object(await response.json())
  if(!Array.isArray(s.models)||s.models.length>100||typeof s.memory_available!=='boolean'||typeof s.knowledge_available!=='boolean'||
    (s.connectivity!=='online'&&s.connectivity!=='offline'&&s.connectivity!=='unknown')||
    (s.agent_isolation!=='process'&&s.agent_isolation!=='bubblewrap'&&s.agent_isolation!=='unsupported')||s.cloud_streaming!==false)throw Error('Invalid system status')
  const models=s.models.map(model)
  if(new Set(models.map(m=>m.model_id)).size!==models.length)throw Error('Duplicate models')
  return {models,connectivity:s.connectivity,memory_available:s.memory_available,knowledge_available:s.knowledge_available,agent_isolation:s.agent_isolation,cloud_streaming:false}
}
export async function providerReady(signal?:AbortSignal):Promise<boolean>{
  const response=await new ApiClient().request('/ready',signal??AbortSignal.timeout(10000))
  return object(await response.json()).status==='ready'
}
export function cloudConfigured(status:SystemStatus|null):boolean{
  return Boolean(status&&status.connectivity!=='offline'&&status.models.some(m=>m.enabled&&m.location==='cloud'&&m.capabilities.includes('text_generation')))
}

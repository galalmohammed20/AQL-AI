import {ApiClient} from './client.ts'
import {validConversationId} from './conversations.ts'

export type AgentTool='add_numbers'|'network_info'
export type AgentContext='none'|'memory'|'knowledge'
export interface AgentOptions{goal:string;maxSteps:number;tool:AgentTool|null;context:AgentContext}
export interface ToolResult{call_id:string;tool_name:AgentTool;status:'success'|'error'|'denied';output:Record<string,unknown>|null;error:string|null}
export interface AgentResult{request_id:string;status:'completed'|'step_limit'|'failed'|'denied';steps:number;tool_results:ToolResult[];answer:string|null;error:string|null}
export type AgentProgress={type:'started';id:string}|{type:'tool';result:ToolResult}
function object(v:unknown):Record<string,unknown>{
  if(typeof v!=='object'||v===null||Array.isArray(v))throw Error('Invalid agent response')
  return v as Record<string,unknown>
}
function id(v:unknown):v is string{return typeof v==='string'&&validConversationId(v)}
function tool(v:unknown):v is AgentTool{return v==='add_numbers'||v==='network_info'}
function text(v:unknown):v is string{return typeof v==='string'&&Boolean(v.trim())&&v.length<=65536}
export function validateAgentOptions(o:AgentOptions){
  if(typeof o.goal!=='string'||!o.goal.trim()||Array.from(o.goal).length>4000||
    !Number.isInteger(o.maxSteps)||o.maxSteps<1||o.maxSteps>20||
    (o.tool!==null&&!tool(o.tool))||(o.context!=='none'&&o.context!=='memory'&&o.context!=='knowledge')||
    (o.tool!==null&&(o.maxSteps<2||o.context!=='none')))throw Error('Invalid agent options')
}
function parseTool(value:unknown):ToolResult{
  const r=object(value)
  if(!id(r.call_id)||!tool(r.tool_name)||(r.status!=='success'&&r.status!=='error'&&r.status!=='denied'))throw Error('Invalid tool result')
  if(r.status!=='success'){
    if(r.output!==null||!text(r.error))throw Error('Invalid error result')
    return {call_id:r.call_id,tool_name:r.tool_name,status:r.status,output:null,error:r.error}
  }
  if(r.error!==null)throw Error('Invalid success result')
  const o=object(r.output)
  let output:Record<string,unknown>
  if(r.tool_name==='add_numbers'){
    if(Object.keys(o).length!==1||typeof o.result!=='number'||!Number.isSafeInteger(o.result)||Math.abs(o.result)>2000000)throw Error('Invalid addition result')
    output={result:o.result}
  }else{
    if(Object.keys(o).length!==6||(o.version!==4&&o.version!==6)||
      typeof o.prefix_length!=='number'||!Number.isInteger(o.prefix_length)||o.prefix_length<0||o.prefix_length>(o.version===4?32:128)||
      ![o.network,o.network_address,o.netmask].every(v=>typeof v==='string'&&v.length<=64&&/^[0-9a-fA-F.:/]+$/.test(v)))throw Error('Invalid network result')
    const total=2n**BigInt((o.version===4?32:128)-o.prefix_length)
    if(typeof o.total_addresses!=='number'||o.total_addresses!==Number(total))throw Error('Invalid address count')
    // JSON numbers cannot represent arbitrary IPv6 counts as decimal strings; show exact count.
    output={network:o.network,version:o.version,network_address:o.network_address,prefix_length:o.prefix_length,netmask:o.netmask,total_addresses:total.toString()}
  }
  return {call_id:r.call_id,tool_name:r.tool_name,status:'success',output,error:null}
}
function parseDone(value:unknown,requestId:string,history:ToolResult[],options:AgentOptions):AgentResult{
  const r=object(value)
  if(r.request_id!==requestId||(r.status!=='completed'&&r.status!=='failed'&&r.status!=='denied'&&r.status!=='step_limit')||
    typeof r.steps!=='number'||!Number.isInteger(r.steps)||r.steps<1||r.steps>options.maxSteps||r.steps<history.length||
    !Array.isArray(r.tool_results)||r.tool_results.length!==history.length)throw Error('Invalid agent completion')
  const results=r.tool_results.map(parseTool)
  if(JSON.stringify(results)!==JSON.stringify(history))throw Error('Agent history mismatch')
  if(r.status==='completed'){
    if(!text(r.answer)||r.error!==null||history.some(v=>v.status!=='success')||
      (options.tool!==null&&(history.length!==1||r.steps!==2)))throw Error('Invalid agent answer')
  }else if(r.answer!==null||!text(r.error)||(r.status==='step_limit'&&r.steps!==options.maxSteps))throw Error('Invalid agent failure')
  return {request_id:requestId,status:r.status,steps:r.steps,tool_results:results,answer:r.answer as string|null,error:r.error as string|null}
}
export async function streamAgent(key:string,options:AgentOptions,signal:AbortSignal,onProgress:(progress:AgentProgress)=>void):Promise<AgentResult>{
  if(!key.trim())throw Error('Missing API key')
  validateAgentOptions(options)
  const response=await new ApiClient(key).request('/api/v1/agents/run/stream',signal,{
    goal:options.goal,max_steps:options.maxSteps,required_tool:options.tool,use_memory:options.context==='memory',use_rag:options.context==='knowledge'
  },'text/event-stream')
  if(!response.body)throw Error('Missing agent stream')
  const reader=response.body.getReader()
  const decoder=new TextDecoder('utf-8',{fatal:true})
  let buffer='',name='',lines:string[]=[],received=0,requestId=''
  const history:ToolResult[]=[]
  try{
    while(true){
      const chunk=await reader.read()
      if(chunk.done){decoder.decode();break}
      received+=chunk.value.byteLength
      if(received>1048576)throw Error('Agent stream exceeds limit')
      buffer+=decoder.decode(chunk.value,{stream:true})
      let end:number
      while((end=buffer.indexOf('\n'))!==-1){
        const line=buffer.slice(0,end).replace(/\r$/,'');buffer=buffer.slice(end+1)
        if(line===''){
          const event=name,raw=lines.join('\n');name='';lines=[]
          if(!raw)continue
          const data=object(JSON.parse(raw))
          if(event==='error')throw Error(data.code==='security_output_blocked'?'Agent output blocked':'Agent stream failed')
          if(event==='started'){
            if(requestId||!id(data.request_id))throw Error('Invalid agent start')
            requestId=data.request_id;onProgress({type:'started',id:requestId})
          }else if(event==='tool_result'){
            if(!requestId||history.length>=options.maxSteps||history.some(r=>r.status!=='success'))throw Error('Unexpected tool result')
            const result=parseTool(data)
            if(history.some(r=>r.call_id===result.call_id)||(options.tool!==null&&(history.length||result.tool_name!==options.tool)))throw Error('Unexpected tool call')
            history.push(result);onProgress({type:'tool',result})
          }else if(event==='done'){
            if(!requestId)throw Error('Missing agent start')
            return parseDone(data,requestId,history,options)
          }else throw Error('Unknown agent event')
        }else if(line.startsWith('event:'))name=line.slice(6).trim()
        else if(line.startsWith('data:'))lines.push(line.slice(5).replace(/^ /,''))
      }
    }
    throw Error('Agent stream ended without completion')
  }finally{
    try{await reader.cancel()}catch{/* already closed */}
    reader.releaseLock()
  }
}

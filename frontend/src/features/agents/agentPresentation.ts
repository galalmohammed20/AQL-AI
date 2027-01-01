import type { ToolResult, AgentResult } from '../../api/agents.ts'

const labels = {
  result: ['Result','الناتج'],
  network: ['Network (CIDR)','الشبكة (CIDR)'],
  version: ['IP version','إصدار IP'],
  network_address: ['Network address','عنوان الشبكة'],
  prefix_length: ['Prefix length','طول البادئة'],
  netmask: ['Network mask','قناع الشبكة'],
  total_addresses: ['Total addresses','إجمالي العناوين'],
} as const

export function resultFields(result: ToolResult, locale:'en'|'ar') {
  if (result.status !== 'success' || !result.output) return []
  const keys = result.tool_name === 'add_numbers'
    ? ['result'] as const
    : ['network','version','network_address','prefix_length','netmask','total_addresses'] as const
  const output = result.output
  return keys.map(key=>({key,label:labels[key][locale==='ar'?1:0],value:String(output[key])}))
}

// Collapse only deterministic JSON answers matching the validated tool output.
export function repeatsToolResult(final: AgentResult):boolean {
  if(final.status!=='completed'||final.tool_results.length!==1||!final.answer)return false
  const result=final.tool_results[0]
  if(result.status!=='success'||!result.output)return false
  try{
    const raw:unknown=JSON.parse(final.answer)
    if(!raw||typeof raw!=='object'||Array.isArray(raw))return false
    const values=raw as Record<string,unknown>
    const output=result.output
    return Object.keys(values).length===Object.keys(output).length&&Object.entries(output).every(([key,value])=>{
      if(key==='total_addresses'&&typeof value==='string'){
        return values[key]===value||(typeof values[key]==='number'&&Number.isSafeInteger(values[key])&&String(values[key])===value)
      }
      return values[key]===value
    })
  }catch{return false}
}

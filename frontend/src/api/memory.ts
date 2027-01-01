import { ApiClient } from './client.ts'
import { validConversationId } from './conversations.ts'

export type MemoryKind = 'fact' | 'preference' | 'note'
export interface MemoryRecord {
  memory_id: string
  kind: MemoryKind
  content: string
  created_at: string
  updated_at: string
  source_conversation_id: string | null
}
export interface MemoryMatch { memory: MemoryRecord; score: number }

export function validMemoryKind(value: unknown): value is MemoryKind {
  return value === 'fact' || value === 'preference' || value === 'note'
}
function validId(value: unknown): value is string {
  return typeof value === 'string' && validConversationId(value)
}
function object(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw Error('Invalid memory response')
  return value as Record<string, unknown>
}
function validText(value: unknown, limit = 2000): value is string {
  return typeof value === 'string' && Boolean(value.trim()) && Array.from(value).length <= limit
}
function validDate(value: unknown): value is string {
  return typeof value === 'string' && Number.isFinite(Date.parse(value))
}
function parseRecord(value: unknown): MemoryRecord {
  const row = object(value)
  if (!validId(row.memory_id) || !validMemoryKind(row.kind) || !validText(row.content) ||
      !validDate(row.created_at) || !validDate(row.updated_at) ||
      Date.parse(row.updated_at) < Date.parse(row.created_at) ||
      !(row.source_conversation_id === null || validId(row.source_conversation_id))) throw Error('Invalid memory record')
  return {memory_id:row.memory_id,kind:row.kind,content:row.content,created_at:row.created_at,
    updated_at:row.updated_at,source_conversation_id:row.source_conversation_id}
}
function checkUnique(rows: MemoryRecord[]) {
  if(new Set(rows.map(row=>row.memory_id)).size!==rows.length) throw Error('Duplicate memories')
}
function checkInput(content: string,kind: MemoryKind,confirmed: boolean) {
  if (confirmed !== true || !validText(content) || !validMemoryKind(kind)) throw Error('Invalid or unconfirmed memory change')
}
function checkKey(key: string) {
  if (!key.trim()) throw Error('Missing API key')
}
export async function listMemories(key: string,kind?: MemoryKind,signal?:AbortSignal): Promise<MemoryRecord[]> {
  checkKey(key)
  if (kind !== undefined && !validMemoryKind(kind)) throw Error('Invalid memory kind')
  const response=await new ApiClient(key).request(`/api/v1/memories?limit=100${kind?'&kind='+kind:''}`,signal??AbortSignal.timeout(10000))
  const data:unknown=await response.json()
  if (!Array.isArray(data)||data.length>100) throw Error('Invalid memory list')
  const rows=data.map(parseRecord)
  checkUnique(rows)
  if(kind&&rows.some(row=>row.kind!==kind)) throw Error('Unexpected memory kind')
  return rows
}
export async function searchMemories(key:string,query:string,kind?:MemoryKind,signal?:AbortSignal):Promise<MemoryMatch[]> {
  checkKey(key)
  if(!validText(query,4000)||(kind!==undefined&&!validMemoryKind(kind))) throw Error('Invalid memory query')
  const response=await new ApiClient(key).request('/api/v1/memories/search',signal??AbortSignal.timeout(10000),{query,kind:kind??null,limit:10})
  const data:unknown=await response.json()
  if(!Array.isArray(data)||data.length>10) throw Error('Invalid memory matches')
  const matches=data.map(value=>{
    const row=object(value)
    const memory=parseRecord(row.memory)
    if(typeof row.score!=='number'||!Number.isFinite(row.score)||row.score<0||row.score>1||
       (kind!==undefined&&memory.kind!==kind)) throw Error('Invalid memory match')
    return {memory,score:row.score}
  })
  checkUnique(matches.map(match=>match.memory))
  return matches
}
export async function createMemory(key:string,content:string,kind:MemoryKind,confirmed:boolean):Promise<MemoryRecord> {
  checkKey(key)
  checkInput(content,kind,confirmed)
  const response=await new ApiClient(key).request('/api/v1/memories',AbortSignal.timeout(10000),{content,kind,confirmed})
  if(response.status!==201) throw Error('Invalid creation status')
  const row=parseRecord(await response.json())
  if(row.content!==content||row.kind!==kind||row.source_conversation_id!==null) throw Error('Memory creation mismatch')
  return row
}
export async function updateMemory(key:string,id:string,content:string,kind:MemoryKind,confirmed:boolean):Promise<MemoryRecord> {
  checkKey(key)
  checkInput(content,kind,confirmed)
  if(!validId(id)) throw Error('Invalid memory ID')
  const response=await new ApiClient(key).request(`/api/v1/memories/${id}`,AbortSignal.timeout(10000),{content,kind,confirmed},'application/json','PATCH')
  const row=parseRecord(await response.json())
  if(row.memory_id!==id||row.content!==content||row.kind!==kind) throw Error('Memory update mismatch')
  return row
}
export async function deleteMemory(key:string,id:string,confirmed:boolean):Promise<void> {
  checkKey(key)
  if(!validId(id)||confirmed!==true) throw Error('Invalid or unconfirmed memory deletion')
  const response=await new ApiClient(key).request(`/api/v1/memories/${id}`,AbortSignal.timeout(10000),{confirmed},'application/json','DELETE')
  if(response.status!==204) throw Error('Invalid deletion status')
}

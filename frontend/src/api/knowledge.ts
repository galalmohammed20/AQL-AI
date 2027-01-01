import { ApiClient } from './client.ts'
import { validDigest, validSource } from './citations.ts'
import type { Citation } from '../features/chat/types'

export const MAX_UPLOAD_BYTES = 256 * 1024
export type RetrievalMethod = 'keyword' | 'vector' | 'hybrid' | 'reranked'
export interface KnowledgeDocument {
  document_id: string
  source: string
  title: string
  media_type: string
  sha256: string
  size_bytes: number
  character_count: number
  chunk_count: number
  created_at: string
  schema_version: number
}
export interface KnowledgeStats { documents: number; chunks: number; embeddings: number }
export interface SourceChunk {
  document_id: string; chunk_id: string; source: string; start: number; end: number; text: string
}
export interface KnowledgeHit extends SourceChunk { score: number; index: number; method: RetrievalMethod }

function record(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw Error('Invalid knowledge response')
  return value as Record<string, unknown>
}
function int(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
}
function doc(value: unknown): KnowledgeDocument {
  const row = record(value)
  if (!validDigest(row.document_id) || !validDigest(row.sha256) || !validSource(row.source) ||
    typeof row.title !== 'string' || !row.title.trim() || row.title.length > 512 ||
    (row.media_type !== 'text/plain' && row.media_type !== 'text/markdown') ||
    !int(row.size_bytes) || row.size_bytes === 0 || !int(row.character_count) || !int(row.chunk_count) ||
    typeof row.created_at !== 'string' || !Number.isFinite(Date.parse(row.created_at)) || !int(row.schema_version)) throw Error('Invalid document')
  return {document_id:row.document_id,source:row.source,title:row.title,sha256:row.sha256,media_type:row.media_type,
    size_bytes:row.size_bytes,character_count:row.character_count,chunk_count:row.chunk_count,created_at:row.created_at,schema_version:row.schema_version}
}
function sourceChunk(value: unknown): SourceChunk {
  const row = record(value)
  if (!validDigest(row.document_id) || !validDigest(row.chunk_id) || !validSource(row.source) ||
    !int(row.start) || !int(row.end) || row.end <= row.start ||
    typeof row.text !== 'string' || !row.text.trim() || row.text.length > 8192 ||
    Array.from(row.text).length !== row.end-row.start) throw Error('Invalid source')
  return {document_id:row.document_id,chunk_id:row.chunk_id,source:row.source,start:row.start,end:row.end,text:row.text}
}
function methodIsValid(value: unknown): value is RetrievalMethod {
  return value === 'keyword' || value === 'vector' || value === 'hybrid' || value === 'reranked'
}
export function validateUpload(file: Pick<File, 'name' | 'size'>) {
  if (!file.name || file.name !== file.name.trim() || file.name.length > 120 || file.name.startsWith('.') ||
      /[\\/:\p{C}]/u.test(file.name) || !/\.(txt|md)$/i.test(file.name) ||
      !int(file.size) || file.size === 0 || file.size > MAX_UPLOAD_BYTES) throw Error('Invalid text file')
}
export async function uploadDocument(key: string, file: File): Promise<KnowledgeDocument> {
  validateUpload(file)
  const bytes = new Uint8Array(await file.arrayBuffer())
  if (bytes.length !== file.size || bytes.length > MAX_UPLOAD_BYTES) throw Error('Invalid file size')
  let binary = ''
  for (let i=0; i<bytes.length; i+=8192) binary += String.fromCharCode(...bytes.subarray(i,i+8192))
  const response = await new ApiClient(key).request('/api/v1/knowledge/documents/upload',
    AbortSignal.timeout(120000), {filename:file.name,content_base64:btoa(binary),confirmed:true})
  const document = doc(await response.json())
  if (document.source !== 'uploads/'+file.name || document.size_bytes !== file.size) throw Error('Upload mismatch')
  return document
}
export async function listDocuments(key: string, offset = 0, signal?: AbortSignal): Promise<KnowledgeDocument[]> {
  if (!int(offset) || offset > 1000000) throw Error('Invalid offset')
  const response = await new ApiClient(key).request(`/api/v1/knowledge/documents?limit=50&offset=${offset}`, signal ?? AbortSignal.timeout(10000))
  const data: unknown = await response.json()
  if (!Array.isArray(data) || data.length > 50) throw Error('Invalid document list')
  const rows = data.map(doc)
  if (new Set(rows.map(row=>row.document_id)).size !== rows.length) throw Error('Duplicate documents')
  return rows
}
export async function knowledgeStats(key: string, signal?: AbortSignal): Promise<KnowledgeStats> {
  const response = await new ApiClient(key).request('/api/v1/knowledge/stats',signal ?? AbortSignal.timeout(10000))
  const row = record(await response.json())
  if (!int(row.documents) || !int(row.chunks) || !int(row.embeddings)) throw Error('Invalid stats')
  return {documents:row.documents,chunks:row.chunks,embeddings:row.embeddings}
}
export async function searchKnowledge(key: string, query: string, method: RetrievalMethod): Promise<KnowledgeHit[]> {
  if (!query.trim() || Array.from(query).length > 2000 || !methodIsValid(method)) throw Error('Invalid search')
  const response = await new ApiClient(key).request('/api/v1/knowledge/search',AbortSignal.timeout(30000),{query,method,limit:10})
  const data: unknown = await response.json()
  if (!Array.isArray(data) || data.length > 10) throw Error('Invalid search results')
  return data.map(value=>{
    const chunk = sourceChunk(value)
    const row = record(value)
    if (!int(row.index) || typeof row.score !== 'number' || !Number.isFinite(row.score) || !methodIsValid(row.method)) throw Error('Invalid retrieval result')
    return {...chunk,index:row.index,score:row.score,method:row.method}
  })
}
export async function deleteDocument(key: string, id: string) {
  if (!validDigest(id)) throw Error('Invalid document identifier')
  const response = await new ApiClient(key).request(`/api/v1/knowledge/documents/${id}`, AbortSignal.timeout(10000), {confirmed:true}, 'application/json', 'DELETE')
  if (response.status !== 204) throw Error('Invalid deletion response')
}
export async function getSourceChunk(key: string,citation: Citation): Promise<SourceChunk> {
  if (!validDigest(citation.document_id) || !validDigest(citation.chunk_id)) throw Error('Invalid source ID')
  const response = await new ApiClient(key).request(`/api/v1/knowledge/documents/${citation.document_id}/chunks/${citation.chunk_id}`,AbortSignal.timeout(10000))
  const chunk = sourceChunk(await response.json())
  if (chunk.document_id !== citation.document_id || chunk.chunk_id !== citation.chunk_id ||
      chunk.source !== citation.source || chunk.start !== citation.start || chunk.end !== citation.end) throw Error('Source mismatch')
  return chunk
}

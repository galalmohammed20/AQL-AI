import type { Citation, RagMetadata, RagStatus } from '../features/chat/types'

export function validDigest(value: unknown): value is string {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
}

export function validSource(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0 && value.length <= 512 &&
    !value.startsWith('/') && !value.includes('\\') && !value.includes(':') &&
    !value.split('/').some(part => part === '..' || !part) && !/\p{C}/u.test(value)
}

export function parseRagMetadata(value: unknown, answer?: string): RagMetadata {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw Error('Invalid citation metadata')
  const row = value as Record<string, unknown>
  const status = row.rag_status
  if (status !== 'cited' && status !== 'no_references' && status !== 'insufficient_context') throw Error('Invalid RAG status')
  if (!Array.isArray(row.citations) || row.citations.length > 20 || (status === 'cited') !== (row.citations.length > 0)) throw Error('Invalid citations')
  const seen = new Set<string>()
  const citations: Citation[] = row.citations.map((item: unknown) => {
    if (typeof item !== 'object' || item === null || Array.isArray(item)) throw Error('Invalid citation')
    const c = item as Record<string, unknown>
    if (typeof c.label !== 'string' || !/^S[1-9][0-9]{0,2}$/.test(c.label) || seen.has(c.label) ||
        !validDigest(c.document_id) || !validDigest(c.chunk_id) || !validSource(c.source) ||
        typeof c.start !== 'number' || typeof c.end !== 'number' || !Number.isSafeInteger(c.start) || !Number.isSafeInteger(c.end) || c.start < 0 || c.end <= c.start || c.end-c.start > 4096) throw Error('Invalid citation')
    seen.add(c.label)
    return {label:c.label, document_id:c.document_id, chunk_id:c.chunk_id, source:c.source, start:c.start,end:c.end}
  })
  if (answer !== undefined && status === 'cited') {
    const labels = new Set((answer.match(/\[S[1-9][0-9]*\]/g) ?? []).map(marker => marker.slice(1,-1)))
    if (labels.size !== seen.size || [...labels].some(label => !seen.has(label))) throw Error('Citation mismatch')
  }
  return {rag_status:status as RagStatus,citations}
}

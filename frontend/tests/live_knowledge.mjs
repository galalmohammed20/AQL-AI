import assert from 'node:assert/strict'
import {ApiClient,ApiError} from '../src/api/client.ts'
import {uploadDocument,listDocuments,knowledgeStats,searchKnowledge,getSourceChunk,deleteDocument} from '../src/api/knowledge.ts'
import {createConversation,getConversation} from '../src/api/conversations.ts'
import {streamChat} from '../src/api/stream.ts'
const {AQL_TEST_ORIGIN:origin,AQL_TEST_KEY:key,AQL_TEST_PROJECT:project,AQL_TEST_CODE:code}=process.env
assert.ok(origin&&key&&project&&code)
globalThis.window={location:{origin}}
assert.equal(await new ApiClient(key).health(),true)
await assert.rejects(listDocuments('wrong'),e=>e instanceof ApiError&&e.status===401)
console.log('PASS authenticated local knowledge')
const content=`The code for ${project} is ${code}.`
const file=new File([content],'project.txt')
const doc=await uploadDocument(key,file)
assert.equal(doc.source,'uploads/project.txt')
assert.equal((await knowledgeStats(key)).documents,1)
assert.equal((await listDocuments(key))[0].document_id,doc.document_id)
console.log('PASS browser-style upload, list, stats')
const hits=await searchKnowledge(key,project,'reranked')
assert.equal(hits[0].document_id,doc.document_id)
assert.equal(hits[0].text,content)
console.log('PASS local retrieval')
const {conversation_id:id}=await createConversation(key,AbortSignal.timeout(10000))
const question=`What is the code for ${project}? Answer briefly and cite the reference as [S1].`
const answer=await streamChat(key,question,id,AbortSignal.timeout(120000),()=>{throw Error('Provisional answer exposed')},true)
assert.equal(answer.rag.rag_status,'cited')
assert.ok(answer.reply.includes(code),'Model did not return expected value')
const citation=answer.rag.citations[0]
assert.equal(citation.document_id,doc.document_id)
console.log('PASS end-to-end RAG with validated source and no provisional display')
const chunk=await getSourceChunk(key,citation)
assert.equal(chunk.text,content)
const history=await getConversation(key,id)
assert.deepEqual(history.messages[1].rag,answer.rag)
assert.equal(history.messages[0].content,question)
console.log('PASS exact source preview and citation persistence')
await deleteDocument(key,doc.document_id)
assert.equal((await knowledgeStats(key)).documents,0)
await assert.rejects(getSourceChunk(key,citation),e=>e instanceof ApiError&&e.status===404)
assert.deepEqual((await getConversation(key,id)).messages[1].rag,answer.rag)
console.log('PASS removal, unavailable source and retained historical citation')
const empty=await streamChat(key,question,id,AbortSignal.timeout(120000),()=>{throw Error('Provisional answer exposed')},true)
assert.equal(empty.rag.rag_status,'no_references')
assert.deepEqual(empty.rag.citations,[])
console.log('PASS empty knowledge fallback')
console.log('KNOWLEDGE INTEGRATION PASSED (7 groups)')

# Phase 13 — Knowledge workspace and local RAG

Implemented:
- Authenticated browser upload of UTF-8 TXT/Markdown, maximum 256 KiB per file. JSON carries Base64 bytes; no multipart dependency. MIME/suffix are not alone trusted: strict UTF-8 parser, size, basename, and control-character validation.
- Uploads use virtual source labels uploads/<filename>. No original files written to the filesystem; normalized text chunks/metadata/hash stored in existing knowledge SQLite database. Same name and content uses the same identity; changed content can coexist as a separate version. No source overwrites.
- Menu Knowledge: stats, document pages, index removal with explicit confirmation, local search (keyword/vector/hybrid/reranked), search excerpts, and transfer question to chat.
- Composer: add to persistent knowledge base; explicit RAG toggle (searches all indexed knowledge, not per-conversation attachments).
- SSE client buffers provisional RAG text until citation metadata and matching done event. Validates IDs, labels, source names, offsets and status. No unvalidated RAG fragments shown. Normal SSE unchanged.
- Original history and citations preserved; authenticated exact chunk preview validates identity. After removal, historical citations remain but deleted chunks cannot be fetched.
- Cloud remains disabled; memory is disabled in this frontend flow; RAG uses only trusted local provider.
- No database migration and no new dependencies. No PDF/DOCX/image/audio support yet. Hash embeddings are not semantic transformer embeddings. Citation validity is not proof of factual entailment. Database is not encrypted at rest; deletion from index is not secure physical erasure and does not delete original local files or past conversation text.

## API additions
POST /api/v1/knowledge/documents/upload
GET /api/v1/knowledge/documents/{document_id}/chunks/{chunk_id}

## Tests
```bash
LLM_PROVIDER=echo .venv/bin/python -m unittest discover -s tests -q
LLM_PROVIDER=echo .venv/bin/python -m scripts.verify_knowledge_frontend
LLAMA_CPP_MAX_TOKENS=96 LLAMA_CPP_TEMPERATURE=0 .venv/bin/python -m scripts.verify_knowledge_frontend --real
```
Real inference requires the configured llama.cpp running. Both integration modes create only temporary databases, not the normal user data.

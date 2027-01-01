# Phase 13 — Conversation management

- SQLite schema V4 adds conversation_ui and a revision trigger. Core V1–V3 records remain intact.
- Existing conversation titles derive from the first user message (up to 120 characters).
- Authenticated catalog listing, secret-safe POST search, PATCH title/pin, POST open and confirmed DELETE.
- The UI requests the catalog only after key verification; keys and chat content are never stored in browser storage by this feature.
- Date groups, server pagination, explicit search, saved pins/renames and last opened or last updated conversation recovery.
- Existing DELETE cascades conversation messages, citations, summaries and source-linked memories, not standalone memories.
- Single-user local deployment. Search is literal; SQLite lower() case-folding is limited to ASCII. Offset pagination can shift if another client writes; refresh.
- Last opened restoration is skipped if a draft or active chat already exists.
- Auto-generated titles are excerpts, not LLM-generated titles. No external AI calls.
- Before upgrading, stop the backend and take a verified backup. Schema V3 code cannot open a V4 database.
- Database backups contain private data and retain deleted records until managed separately. No secure erasure or encryption at rest is promised.

Routes:
- GET /api/v1/conversations?limit=50&offset=0
- POST /api/v1/conversations/search
- PATCH /api/v1/conversations/{conversation_id}
- POST /api/v1/conversations/{conversation_id}/open
- DELETE /api/v1/conversations/{conversation_id} (confirmed: true)

See https://sqlite.org/backup.html and https://sqlite.org/foreignkeys.html.

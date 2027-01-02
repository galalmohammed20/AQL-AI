# Phase 18 — Web & Mobile Product Engineering: batch 01

## Web changes

- Bilingual workspace starter cards fill the draft without sending it.
- Public backend readiness is checked on mount and every 30 seconds after
  the last check, with a five-second deadline. No bearer on readiness calls.
- Connection action opens Settings; existing authentication remains required.
- Original AQL brand icon, install metadata and production service worker.
- Network-only navigation: no CacheStorage, private response caching,
  background sync, queued mutations, or offline generation.
- Development and preview are bound to loopback. API and health proxy
  remain same-origin. No backend, database, keys or dependency changes.

## Verification

Use `bash scripts/verify_phase18_web.sh` from the repository.
Run `bash aql start` for the three local services if they are stopped.
Use existing dev origin for normal work: http://localhost:5173.
For PWA after build, use a separate terminal:

    cd frontend
    npm run preview -- --host 127.0.0.1 --port 4173 --strictPort

Open http://localhost:4173. Verify the key in Settings on this new
origin. Check readiness, starter drafts, normal local response,
memory, knowledge and agent operations; switch Arabic/English and
light/dark, resize to mobile width, check browser install menu.
After a successful service worker registration and reload, stop only
the preview process and navigate to the exact root: a static offline
notice should appear. Restart preview and retry. Do not stop a model
during an active request.

No actual application hosting, Android binary or remote access is
included. Browser install UI varies by browser. Preview is for local
verification, not public production deployment. Internet loss alone
does not prevent local inference if all local services remain up.
Native mobile and authenticated HTTPS access are separate next steps.

/* Network-only app navigation. This worker never uses CacheStorage, never
 * handles API/health/SSE requests, and never queues mutations. */
const offline = `<!doctype html>
<html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AQL AI — Offline</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#101b29;color:#e9f2f4;font:16px system-ui,sans-serif;padding:24px;box-sizing:border-box}main{max-width:420px;width:100%}strong{color:#5ddbc4;font-size:28px}p{line-height:1.7}a{display:inline-block;color:#101b29;background:#5ddbc4;padding:12px 18px;border-radius:10px;font-weight:bold;text-decoration:none}small{display:block;color:#a6b8c6;line-height:1.7;margin:18px 0}</style>
<main><strong dir="ltr">AQL AI</strong><h1>الخادم غير متاح</h1><p>شغّل واجهة AQL AI المحلية ثم أعد المحاولة. لا يمكن توليد الإجابات دون الخادم.</p>
<small lang="en" dir="ltr">The local workspace is unreachable. Start AQL AI and retry. No conversation data is stored by this worker.</small><a href="/">إعادة المحاولة / Retry</a></main></html>`

self.addEventListener('fetch', event => {
  const request = event.request
  const url = new URL(request.url)
  if (request.method !== 'GET' || request.mode !== 'navigate'
      || url.origin !== self.location.origin || url.pathname !== '/'
      || url.search || request.headers.has('Authorization')) return
  event.respondWith(fetch(request, {cache:'no-store'}).catch(() => new Response(offline, {
    status: 503,
    headers: {
      'Content-Type':'text/html; charset=utf-8',
      'Cache-Control':'no-store',
      'Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
      'X-Content-Type-Options':'nosniff',
    },
  })))
})

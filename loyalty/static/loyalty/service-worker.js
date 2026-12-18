/* Network-only PWA worker. Never cache private loyalty cards, CSRF forms,
   check-in QR codes, visit ledgers, or redemption codes. */
self.addEventListener("install", (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
const offlineMessage = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Connection needed</title><style>body{margin:0;background:#fff9ef;color:#19363d;font:16px system-ui,sans-serif;display:grid;min-height:100vh;place-items:center}main{max-width:360px;margin:20px;background:#fff;padding:26px;border-radius:20px;border-top:5px solid #ffce59}h1{color:#086a72;font-size:25px}a{display:block;margin-top:20px;padding:12px;text-align:center;border-radius:10px;background:#086a72;color:#fff;text-decoration:none;font-weight:bold}</style></head><body><main><h1>Connect to the internet</h1><p>Your loyalty card needs an internet connection to check in and redeem rewards.</p><a href="/">Try again</a></main></body></html>';
self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || request.mode !== "navigate" || new URL(request.url).origin !== self.location.origin) return;
  event.respondWith(fetch(request).catch(() => new Response(offlineMessage, {
    status: 503, headers: {"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store"}
  })));
});

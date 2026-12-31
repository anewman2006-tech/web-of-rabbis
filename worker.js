/* Our Mesorah worker: static site + suggestion inbox.
   Visitors POST /api/suggest (Add link / Add person / Add a note / Send feedback);
   submissions land in KV for Muse to confirm and enter — visitors never
   need an account or GitHub. Muse reads them via the authenticated
   /api/inbox endpoints (INBOX_TOKEN secret binding). */
const TYPES = new Set(['link', 'person', 'report', 'add-note', 'feedback']); // 'report' kept for cached old clients
const FEEDBACK_SUBSECTIONS = new Set(['mistake', 'website', 'idea', 'other']);
const MAX_BODY = 16384, MAX_TEXT = 8000, RATE_LIMIT = 20; // per IP per hour

function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }
  });
}
function authed(request, env) {
  const h = request.headers.get('Authorization') || '';
  const given = h.startsWith('Bearer ') ? h.slice(7) : '';
  const want = env.INBOX_TOKEN || '';
  if (!want || given.length !== want.length) return false;
  let diff = 0;
  for (let i = 0; i < want.length; i++) diff |= given.charCodeAt(i) ^ want.charCodeAt(i);
  return diff === 0;
}
async function sha256hex(s) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
}

async function handleSuggest(request, env) {
  const origin = request.headers.get('Origin');
  const okHosts = new Set([new URL(request.url).host, 'ourmesorah.pages.dev']);
  if (origin && !okHosts.has(new URL(origin).host))
    return json({ ok: false, error: 'bad origin' }, 403);
  const raw = await request.text();
  if (raw.length > MAX_BODY) return json({ ok: false, error: 'too large' }, 413);
  let body;
  try { body = JSON.parse(raw); } catch { return json({ ok: false, error: 'bad json' }, 400); }
  // Honeypot: bots fill the hidden field; pretend success, store nothing.
  if (body.website) return json({ ok: true });
  const type = body.type, title = String(body.title || '').slice(0, 200);
  const text = String(body.text || '').trim();
  if (!TYPES.has(type) || !text || text.length > MAX_TEXT)
    return json({ ok: false, error: 'invalid submission' }, 400);
  const fields = (body.fields && typeof body.fields === 'object' && !Array.isArray(body.fields))
    ? body.fields : {};
  if (type === 'feedback' && !FEEDBACK_SUBSECTIONS.has(fields.subsection))
    return json({ ok: false, error: 'invalid subsection' }, 400);
  if (JSON.stringify(fields).length > MAX_TEXT)
    return json({ ok: false, error: 'fields too large' }, 413);

  // Simple per-IP rate limit (hashed IP, 1-hour window).
  // X-Visitor-IP is set by the Pages proxy (ourmesorah.pages.dev front door);
  // direct visitors to this worker fall back to CF-Connecting-IP.
  const ip = request.headers.get('X-Visitor-IP')
    || request.headers.get('CF-Connecting-IP') || 'unknown';
  const rateKey = 'rate:' + (await sha256hex(ip)).slice(0, 32);
  const count = parseInt(await env.SUGGESTIONS.get(rateKey) || '0', 10);
  if (count >= RATE_LIMIT) return json({ ok: false, error: 'rate limited' }, 429);
  await env.SUGGESTIONS.put(rateKey, String(count + 1), { expirationTtl: 3600 });

  const id = Date.now().toString(36) + '-' + crypto.randomUUID();
  const sub = {
    id, type, title, text, fields,
    ...(type === 'feedback' ? { subsection: fields.subsection } : {}),
    lang: body.lang === 'he' ? 'he' : 'en',
    ts: new Date().toISOString(), processed: false
  };
  await env.SUGGESTIONS.put('sub:' + id, JSON.stringify(sub),
    { metadata: { processed: false, ts: sub.ts, type } });
  return json({ ok: true, id });
}

async function handleInbox(request, env, url) {
  if (!authed(request, env)) return json({ ok: false, error: 'unauthorized' }, 401);
  if (request.method === 'GET') {
    const all = url.searchParams.get('status') === 'all';
    const list = await env.SUGGESTIONS.list({ prefix: 'sub:', limit: 1000 });
    const subs = [];
    for (const k of list.keys) {
      if (!all && k.metadata && k.metadata.processed) continue;
      const v = await env.SUGGESTIONS.get(k.name);
      if (!v) continue;
      const sub = JSON.parse(v);
      if (all || !sub.processed) subs.push(sub);
    }
    subs.sort((a, b) => a.ts < b.ts ? -1 : 1);
    return json({ ok: true, count: subs.length, submissions: subs });
  }
  if (request.method === 'POST' && url.pathname === '/api/inbox/processed') {
    let body;
    try { body = await request.json(); } catch { return json({ ok: false, error: 'bad json' }, 400); }
    const ids = Array.isArray(body.ids) ? body.ids.slice(0, 200) : [];
    let marked = 0;
    for (const id of ids) {
      const v = await env.SUGGESTIONS.get('sub:' + id);
      if (!v) continue;
      const sub = JSON.parse(v);
      sub.processed = true;
      sub.processedAt = new Date().toISOString();
      if (body.outcome) sub.outcome = String(body.outcome).slice(0, 1000);
      await env.SUGGESTIONS.put('sub:' + id, JSON.stringify(sub),
        { metadata: { processed: true, ts: sub.ts, type: sub.type } });
      marked++;
    }
    return json({ ok: true, marked });
  }
  return json({ ok: false, error: 'not found' }, 404);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/api/suggest' && request.method === 'POST')
      return handleSuggest(request, env);
    if (url.pathname === '/api/inbox' || url.pathname === '/api/inbox/processed')
      return handleInbox(request, env, url);
    if (url.pathname === '/api/health') return json({ ok: true });
    if (url.pathname.startsWith('/api/')) return json({ ok: false, error: 'not found' }, 404);
    return env.ASSETS.fetch(request);
  }
};

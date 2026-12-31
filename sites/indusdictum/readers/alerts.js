// Web push alerts for the readers' service (worker.js calls alerts() for /alerts/* and /wp/alert,
// after its own origin, key and rate checks). Test: node alerts.test.mjs
const enc = new TextEncoder();
const b64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const json = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const hex = async t => [...new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(t)))].map(b => b.toString(16).padStart(2, '0')).join('');
// Only the browser makers' own push services: nobody can make this service call another address.
const HOSTS = /^(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com|([a-z0-9-]+\.)*push\.apple\.com|([a-z0-9-]+\.)*notify\.windows\.com|jmt\d+\.google\.com)$/;
const TOPIC = /^(all|writer:[a-z0-9_-]{1,60}|section:[a-z0-9_-]{1,60}|reply:\d{1,12})$/;
const EC = { name: 'ECDSA', namedCurve: 'P-256' };
export const BATCH = 40; // a free Worker may make 50 outside calls per request

async function key(env) { // made once by the service itself, so nobody ever sees or copies it
  let r = await env.DB.prepare('SELECT jwk FROM alert_key WHERE id = 1').first();
  if (!r) {
    const k = await crypto.subtle.generateKey(EC, true, ['sign', 'verify']);
    await env.DB.prepare('INSERT OR IGNORE INTO alert_key (id, jwk) VALUES (1, ?)').bind(JSON.stringify(await crypto.subtle.exportKey('jwk', k.privateKey))).run();
    r = await env.DB.prepare('SELECT jwk FROM alert_key WHERE id = 1').first();
  }
  const j = JSON.parse(r.jwk), raw = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
  return { priv: await crypto.subtle.importKey('jwk', { kty: j.kty, crv: j.crv, x: j.x, y: j.y, d: j.d }, EC, false, ['sign']), pub: b64(new Uint8Array([4, ...raw(j.x), ...raw(j.y)])) };
}
async function pass(k, origin, contact) { // the signed note that proves the alert comes from this site
  const h = b64(enc.encode('{"typ":"JWT","alg":"ES256"}')) + '.' + b64(enc.encode(JSON.stringify({ aud: origin, exp: Math.floor(Date.now() / 1000) + 43200, sub: contact })));
  return `vapid t=${h}.${b64(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, k.priv, enc.encode(h)))}, k=${k.pub}`;
}
const drop = (env, id) => env.DB.batch([env.DB.prepare('DELETE FROM alert_topics WHERE sub = ?').bind(id), env.DB.prepare('DELETE FROM alert_subs WHERE id = ?').bind(id)]);
const good = e => { try { const u = new URL(e); return e.length < 1000 && u.protocol === 'https:' && !u.port && !u.username && HOSTS.test(u.hostname); } catch { return false; } };

export async function alerts(req, env, o) {
  const path = new URL(req.url).pathname, body = async () => { try { return JSON.parse(await req.text()) || {}; } catch { return {}; } };
  if (req.method === 'GET' && path === '/alerts/key') return json({ key: (await key(env)).pub });
  if (req.method === 'GET' && path === '/alerts/latest') {
    const r = await env.DB.prepare('SELECT data FROM alert_sent ORDER BY at DESC LIMIT 1').first();
    return r ? json(JSON.parse(r.data)) : json({}, 404);
  }
  if (req.method !== 'POST') return null;
  if (path === '/alerts/on') {
    const b = await body(), topics = [...new Set(Array.isArray(b.topics) ? b.topics.map(String) : [])].filter(t => TOPIC.test(t)).slice(0, 50);
    if (!good(String(b.endpoint || '')) || !topics.length) return json({ error: 'This browser’s alert address was not accepted.' }, 400);
    const id = await hex(b.endpoint);
    await env.DB.batch([env.DB.prepare('INSERT OR IGNORE INTO alert_subs (id, endpoint, at) VALUES (?, ?, ?)').bind(id, b.endpoint, Date.now()), env.DB.prepare('DELETE FROM alert_topics WHERE sub = ?').bind(id), ...topics.map(t => env.DB.prepare('INSERT INTO alert_topics (sub, topic) VALUES (?, ?)').bind(id, t))]);
    return json({ ok: true, topics });
  }
  if (path === '/alerts/off') { await drop(env, await hex(String((await body()).endpoint || ''))); return json({ ok: true }); }
  if (path === '/wp/alert') { // WordPress calls this again with "next" until next is empty
    if (!o.wp) return json({ error: 'No.' }, 403);
    const b = await body(), topics = (b.topics || []).filter(t => TOPIC.test(t)).slice(0, 20);
    if (!b.id || !b.title || !topics.length || !String(b.url).startsWith('/') || String(b.url).startsWith('//')) return json({ error: 'Incomplete alert.' }, 400);
    const data = { id: String(b.id), title: String(b.title).slice(0, 120), body: String(b.body || '').slice(0, 240), url: o.site + b.url };
    if (!b.next) { const r = await env.DB.prepare('INSERT OR IGNORE INTO alert_sent (id, data, at) VALUES (?, ?, ?)').bind(data.id, JSON.stringify(data), Date.now()).run(); if (!r.meta.changes) return json({ sent: 0, gone: 0, next: '', already: true }); }
    const q = topics.map(() => '?').join(','), { results } = await env.DB.prepare(`SELECT DISTINCT s.id, s.endpoint FROM alert_subs s JOIN alert_topics t ON t.sub = s.id WHERE t.topic IN (${q}) AND s.id > ? ORDER BY s.id LIMIT ${BATCH}`).bind(...topics, String(b.next || '')).all();
    const k = await key(env), passes = {}; let sent = 0, gone = 0;
    await Promise.all(results.map(async s => {
      const origin = new URL(s.endpoint).origin;
      try {
        const r = await fetch(s.endpoint, { method: 'POST', redirect: 'manual', headers: { Authorization: await (passes[origin] ||= pass(k, origin, o.contact)), TTL: '86400', Urgency: 'normal', 'Content-Length': '0' } });
        if (r.status === 404 || r.status === 410) { gone++; await drop(env, s.id); } else if (r.ok) sent++;
      } catch { /* one browser out of reach must not stop the others */ }
    }));
    return json({ sent, gone, next: results.length === BATCH ? results[BATCH - 1].id : '' });
  }
  return null;
}

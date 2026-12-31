// Readers' service: comments, sign-in, reader forms, newsletter, search, most read and polls.
// One code, one Worker and D1 database per site (indus-readers, dictum-readers).
// WordPress is the master copy. It collects what readers send (/wp/pull) and publishes approved threads (/wp/thread).
// Vars: BOX (SHA-256 of the key WordPress made), GOOGLE_CLIENT, TURNSTILE_SITE, FROM, BREVO_LIST,
// SITE_NAME, DOMAIN, MAILS_A_DAY (all sites share Brevo's 300 a day).
// Secrets, entered by the owner: BREVO_KEY, TURNSTILE_SECRET.
import { alerts } from "./alerts.js";

const MIN = 60e3, DAY = 864e5, MAX_TEXT = 1500, MAX_BYTES = 20000, MAX_WAITING = 2000;
const FORMS = ["letter", "tip", "correction", "writeforus"];
const LINK = /(https?:\/\/|www\.|\b[\w-]+\.(com|net|org|in|info|xyz|ru|io|co)\b)/i;

const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const hash = async s => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
const random = () => hex(crypto.getRandomValues(new Uint8Array(32)));
const clean = (s, n) => String(s ?? "").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").trim().slice(0, n);
const isEmail = e => /^[^\s@<>"',;]+@[^\s@<>"',;]+\.[^\s@<>"',;]{2,}$/.test(e) && e.length <= 100;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const siteName = env => env.SITE_NAME || "Indus Dictum";
const domain = env => env.DOMAIN || "indusdictum.com";
const origins = env => { const d = domain(env); return [`https://${d}`, `https://www.${d}`, `https://wp.${d}`, `https://${d.split(".")[0]}.pages.dev`]; };
const today = () => Math.floor((Date.now() + 330 * MIN) / DAY);   // the day in India

class Fail extends Error { constructor(msg, status = 400) { super(msg); this.status = status; } }

const q = (env, sql, ...v) => env.DB.prepare(sql).bind(...v);
const first = (env, sql, ...v) => q(env, sql, ...v).first();

async function visitor(req, env) {
  const ip = req.headers.get("CF-Connecting-IP") || "", net = ip.includes(":") ? ip.split(":").slice(0, 4).join(":") : ip;
  return hash(net + today() + env.BOX);   // the address itself is never stored
}
// no more than `most` of one kind of thing in `span` from one visitor or for one address
async function limit(env, key, most, span) {
  const now = Date.now();
  await q(env, "DELETE FROM hits WHERE at < ?", now).run();
  if ((await first(env, "SELECT COUNT(*) n FROM hits WHERE who = ?", key)).n >= most) throw new Fail("Too many tries. Please wait a while.", 429);
  await q(env, "INSERT INTO hits (who, at) VALUES (?, ?)", key, now + span).run();
}
async function human(req, env, token) {
  if (!env.TURNSTILE_SECRET) return;
  const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
    method: "POST", body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: String(token || ""), remoteip: req.headers.get("CF-Connecting-IP") || "" }),
  });
  if (!(await r.json()).success) throw new Fail("Please complete the “I am human” check and try again.", 403);
}
async function mail(env, to, subject, lines, link) {
  if (!env.BREVO_KEY) throw new Fail("Mail isn’t switched on yet.", 503);
  await limit(env, "mail-all", Number(env.MAILS_A_DAY) || 120, DAY);
  const html = lines.map(l => `<p>${esc(l)}</p>`).join("") + (link ? `<p><a href="${esc(link[1])}">${esc(link[0])}</a></p>` : "");
  const r = await fetch("https://api.brevo.com/v3/smtp/email", {
    method: "POST", headers: { "api-key": env.BREVO_KEY, "content-type": "application/json" },
    body: JSON.stringify({ sender: { name: siteName(env), email: env.FROM }, to: [{ email: to }], subject, htmlContent: html }),
  });
  const out = (await r.text()).slice(0, 300);
  await env.DB.batch([
    q(env, "DELETE FROM maillog WHERE at < ?", Date.now() - 7 * DAY),
    q(env, "INSERT INTO maillog (at, kind, status, out) VALUES (?, ?, ?, ?)", Date.now(), subject.replace(/^\d+ /, "Code: "), r.status, out),
  ]);
  if (!r.ok) throw new Fail("The mail couldn’t be sent. Please try again later.", 502);
}
async function hold(env, kind, data) {
  await q(env, "DELETE FROM waiting WHERE at < ?", Date.now() - 60 * DAY).run();
  if ((await first(env, "SELECT COUNT(*) n FROM waiting")).n >= MAX_WAITING) throw new Fail("Please try again later.", 429);
  await q(env, "INSERT INTO waiting (id, kind, at, data) VALUES (?, ?, ?, ?)", crypto.randomUUID(), kind, Date.now(), JSON.stringify(data)).run();
}
async function signIn(env, name, email, via) {
  const token = random();
  await env.DB.batch([
    q(env, "DELETE FROM sessions WHERE at < ?", Date.now() - 90 * DAY),
    q(env, "INSERT INTO sessions (token, name, email, via, at) VALUES (?, ?, ?, ?, ?)", await hash(token), name, email, via, Date.now()),
  ]);
  return { token, name };
}
const b64 = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
export async function googleUser(env, credential) {
  const bad = new Fail("Google sign-in didn’t work. Please try again.", 403);
  const [h, p, s] = String(credential || "").split(".");
  let head, body;
  try { head = JSON.parse(new TextDecoder().decode(b64(h))); body = JSON.parse(new TextDecoder().decode(b64(p))); } catch { throw bad; }
  const { keys } = await (await fetch("https://www.googleapis.com/oauth2/v3/certs", { cf: { cacheTtl: 3600, cacheEverything: true } })).json();
  const jwk = keys.find(k => k.kid === head.kid);
  if (!jwk || head.alg !== "RS256") throw bad;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const good = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64(s), new TextEncoder().encode(`${h}.${p}`));
  if (!good || body.aud !== env.GOOGLE_CLIENT || !/^(https:\/\/)?accounts\.google\.com$/.test(body.iss) || body.exp * 1000 < Date.now() || !body.email_verified) throw bad;
  return { name: clean(body.name || body.email.split("@")[0], 60), email: body.email.toLowerCase() };
}

async function thread(env, post) {
  const [t, recs] = await env.DB.batch([
    q(env, "SELECT open, closed, data FROM threads WHERE post = ?", post),
    q(env, "SELECT cid, COUNT(*) n FROM recs WHERE post = ? GROUP BY cid", post),
  ]);
  const row = t.results[0], n = Object.fromEntries(recs.results.map(r => [r.cid, r.n]));
  return {
    open: row ? !!row.open : true, closed: row?.closed || "",
    comments: (row ? JSON.parse(row.data) : []).map(c => ({ ...c, rec: n[c.id] || 0 })),
    google: env.GOOGLE_CLIENT || "", turnstile: env.TURNSTILE_SITE || "", email: !!env.BREVO_KEY,
  };
}

async function search(env, p) {
  const words = (p.get("s") || "").slice(0, 100).match(/[\p{L}\p{M}\p{N}]+/gu) || [];
  if (!words.length) return { items: [] };
  const where = ["docs MATCH ?"], v = [words.slice(0, 8).map(w => `"${w}"*`).join(" ")];
  if (p.get("category_name")) { where.push("instr(section, ?) > 0"); v.push(` ${p.get("category_name")} `); }
  if (p.get("author_name")) { where.push("writer = ?"); v.push(p.get("author_name")); }
  if (/^\d{4}$/.test(p.get("year") || "")) { where.push("substr(date, 1, 4) = ?"); v.push(p.get("year")); }
  const { results } = await q(env, `SELECT title, url, date, snippet(docs, 1, '', '', '…', 24) AS text FROM docs WHERE ${where.join(" AND ")} ORDER BY bm25(docs, 8, 1) LIMIT 30`, ...v).all();
  return { items: results };
}

async function poll(env, id) {
  const [p, v] = await env.DB.batch([
    q(env, "SELECT answers, closes FROM polls WHERE id = ?", id),
    q(env, "SELECT choice, COUNT(*) n FROM votes WHERE poll = ? GROUP BY choice", id),
  ]);
  const row = p.results[0];
  if (!row) throw new Fail("That poll is gone.", 404);
  const counts = Array(row.answers).fill(0);
  for (const r of v.results) if (r.choice < row.answers) counts[r.choice] = r.n;
  return { open: !row.closes || Date.now() < row.closes, counts };
}

// what a reader's browser sends
const POSTS = {
  async "/auth/code"(req, env, d) {
    const email = clean(d.email, 100).toLowerCase();
    if (!isEmail(email)) throw new Fail("That email address doesn’t look right.");
    await human(req, env, d.turnstile);
    await limit(env, "code:" + await visitor(req, env), 5, 10 * MIN);
    await limit(env, "code:" + await hash(email), 3, 60 * MIN);
    const code = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1e6).padStart(6, "0");
    await env.DB.batch([
      q(env, "DELETE FROM codes WHERE at < ?", Date.now() - 10 * MIN),
      q(env, "INSERT OR REPLACE INTO codes (email, code, tries, at) VALUES (?, ?, 0, ?)", email, await hash(code + email), Date.now()),
    ]);
    await mail(env, email, `${code} is your ${siteName(env)} code`, [`Your code is ${code}. It works for 10 minutes.`, "If you didn’t ask for it, ignore this mail."]);
    return { ok: true };
  },
  async "/auth/verify"(req, env, d) {
    const email = clean(d.email, 100).toLowerCase(), name = clean(d.name, 60);
    if (name.length < 2) throw new Fail("Please give the name to show with your comments.");
    const row = await first(env, "UPDATE codes SET tries = tries + 1 WHERE email = ? AND at > ? RETURNING code, tries", email, Date.now() - 10 * MIN);
    if (!row || row.tries > 5 || row.code !== await hash(clean(d.code, 6) + email)) throw new Fail("That code is wrong or has expired.", 403);
    await q(env, "DELETE FROM codes WHERE email = ?", email).run();
    return signIn(env, name, email, "email");
  },
  async "/auth/google"(req, env, d) {
    const u = await googleUser(env, d.credential);
    return signIn(env, u.name, u.email, "google");
  },
  async "/comment"(req, env, d) {
    const post = d.post | 0, text = clean(d.text, MAX_TEXT + 1);
    const s = await first(env, "SELECT name, email, via FROM sessions WHERE token = ? AND at > ?", await hash(String(d.token || "")), Date.now() - 90 * DAY);
    if (!s) throw new Fail("Please sign in again.", 401);
    if (!post || text.length < 2) throw new Fail("Please write your comment.");
    if (text.length > MAX_TEXT) throw new Fail(`Please keep it under ${MAX_TEXT} characters.`);
    if ((await first(env, "SELECT open FROM threads WHERE post = ?", post))?.open === 0) throw new Fail("Comments are closed on this article.", 403);
    if (LINK.test(text) && !await first(env, "SELECT 1 FROM trusted WHERE email = ?", await hash(s.email))) throw new Fail("Links aren’t allowed until you have had a comment published.");
    await human(req, env, d.turnstile);
    await limit(env, "say:" + await visitor(req, env), 5, 10 * MIN);
    await hold(env, "comment", { post, parent: d.parent | 0, name: clean(d.name, 60) || s.name, email: s.email, via: s.via, text, notify: !!d.notify });
    return { ok: true };
  },
  async "/recommend"(req, env, d) {
    const who = await visitor(req, env) + ":" + clean(d.browser, 40);
    await limit(env, "rec:" + await visitor(req, env), 30, 10 * MIN);
    const post = d.post | 0, cid = d.id | 0, row = await first(env, "SELECT data FROM threads WHERE post = ?", post);
    if (!row || !JSON.parse(row.data).some(c => c.id === cid)) throw new Fail("That comment is gone.", 404);
    await q(env, "INSERT OR IGNORE INTO recs (post, cid, who) VALUES (?, ?, ?)", post, cid, await hash(clean(d.browser, 40) || who)).run();
    return { ok: true };
  },
  async "/vote"(req, env, d) {
    const id = clean(d.poll, 40), choice = d.choice | 0, browser = clean(d.browser, 40);
    const p = await poll(env, id);
    if (!p.open) throw new Fail("This poll has closed.", 403);
    if (choice < 0 || choice >= p.counts.length || browser.length < 8) throw new Fail("Not accepted.");
    await limit(env, "vote:" + await visitor(req, env), 20, 10 * MIN);
    await q(env, "INSERT OR IGNORE INTO votes (poll, who, choice) VALUES (?, ?, ?)", id, await hash(browser + id), choice).run();
    return poll(env, id);
  },
  async "/report"(req, env, d) {
    await limit(env, "rep:" + await visitor(req, env), 5, 10 * MIN);
    await hold(env, "report", { post: d.post | 0, id: d.id | 0, reason: clean(d.reason, 300) });
    return { ok: true };
  },
  async "/form"(req, env, d) {
    const f = { type: d.type, name: clean(d.name, 80), email: clean(d.email, 100), message: clean(d.message, 5000), page: clean(d.page, 300) };
    if (!FORMS.includes(f.type) || d.botcheck) throw new Fail("Not accepted.");
    if (f.message.length < 10) throw new Fail("Please write a little more.");
    if (f.type !== "tip" && (!f.name || !isEmail(f.email))) throw new Fail("Please give your name and email address.");
    if (f.email && !isEmail(f.email)) throw new Fail("That email address doesn’t look right.");
    await human(req, env, d.turnstile);
    await limit(env, "say:" + await visitor(req, env), 5, 10 * MIN);
    await hold(env, "form", f);
    return { ok: true };
  },
  async "/subscribe"(req, env, d) {
    const email = clean(d.email, 100).toLowerCase();
    if (!isEmail(email)) throw new Fail("That email address doesn’t look right.");
    await human(req, env, d.turnstile);
    await limit(env, "sub:" + await visitor(req, env), 3, 60 * MIN);
    await limit(env, "sub:" + await hash(email), 2, DAY);
    const token = random(), id = await hash(email);
    await env.DB.batch([
      q(env, "DELETE FROM subs WHERE confirmed = 0 AND at < ?", Date.now() - 7 * DAY),
      q(env, "INSERT INTO subs (email, token, address, confirmed, at) VALUES (?, ?, ?, 0, ?) ON CONFLICT (email) DO UPDATE SET token = excluded.token, address = excluded.address, at = excluded.at", id, await hash(token), email, Date.now()),
    ]);
    await mail(env, email, `Confirm your ${siteName(env)} newsletter`, ["Press the link to start getting the newsletter.", "If you didn’t ask for it, ignore this mail."], ["Confirm my subscription", `${new URL(req.url).origin}/confirm?t=${token}`]);
    return { ok: true };
  },
  async "/hit"(req, env, d) {
    const post = d.post | 0;
    if (post > 0) await env.DB.batch([
      q(env, "DELETE FROM views WHERE day < ?", today() - 7),
      q(env, "INSERT INTO views (day, post, n) VALUES (?, ?, 1) ON CONFLICT (day, post) DO UPDATE SET n = n + 1", today(), post),
    ]);
    return { ok: true };
  },
};

// what WordPress sends; only the holder of the key behind BOX gets in
const WP = {
  async "/wp/pull"(env) {
    const [w, top, calls, subs] = await env.DB.batch([
      q(env, "SELECT id, kind, at, data FROM waiting ORDER BY at LIMIT 50"),
      q(env, "SELECT post, SUM(n) n FROM views WHERE day > ? GROUP BY post ORDER BY n DESC LIMIT 10", today() - 7),
      q(env, "SELECT n FROM calls WHERE day = ?", today()),
      q(env, "SELECT COUNT(*) n FROM subs WHERE confirmed = 1"),
    ]);
    return { items: w.results.map(r => ({ ...r, data: JSON.parse(r.data) })), top: top.results.map(r => r.post), calls: calls.results[0]?.n || 0, subscribers: subs.results[0].n };
  },
  async "/wp/done"(env, d) {
    const ids = (d.ids || []).slice(0, 50);
    if (ids.length) await env.DB.batch(ids.map(id => q(env, "DELETE FROM waiting WHERE id = ?", String(id))));
    return { ok: true };
  },
  async "/wp/thread"(env, d) {
    const post = d.post | 0, list = d.comments || [], keep = list.map(c => c.id | 0);
    await env.DB.batch([
      q(env, "INSERT OR REPLACE INTO threads (post, open, closed, data) VALUES (?, ?, ?, ?)", post, d.open ? 1 : 0, clean(d.closed, 30), JSON.stringify(list)),
      q(env, `DELETE FROM recs WHERE post = ? AND cid NOT IN (${keep.join(",") || 0})`, post),
      ...(d.trusted || []).slice(0, 80).map(h => q(env, "INSERT OR IGNORE INTO trusted (email) VALUES (?)", String(h))),
    ]);
    return { ok: true };
  },
  async "/wp/poll"(env, d) {
    const id = clean(d.id, 40), answers = d.answers | 0;
    if (!id || answers < 2 || answers > 6) throw new Fail("Not accepted.");
    await q(env, "INSERT OR REPLACE INTO polls (id, answers, closes) VALUES (?, ?, ?)", id, answers, Number(d.closes) || 0).run();
    return { ok: true };
  },
  async "/wp/index"(env, d) {
    const stmts = [];
    for (const id of (d.remove || []).slice(0, 100)) stmts.push(q(env, "DELETE FROM docs WHERE rowid = ?", id | 0));
    for (const a of (d.docs || []).slice(0, 50)) stmts.push(
      q(env, "DELETE FROM docs WHERE rowid = ?", a.id | 0),
      q(env, "INSERT INTO docs (rowid, title, body, url, date, section, writer) VALUES (?, ?, ?, ?, ?, ?, ?)", a.id | 0, a.title, a.body, a.url, a.date, ` ${a.section} `, a.writer));
    if (stmts.length) await env.DB.batch(stmts);
    return { ok: true };
  },
  async "/wp/mail"(env, d, req) {
    const stop = `${new URL(req.url).origin}/stop?c=${d.id | 0}&k=${clean(d.stop, 64)}`;
    const reply = d.kind === "reply";
    await mail(env, clean(d.to, 100), reply ? "Someone replied to your comment" : "Your comment is published",
      [reply ? `There is a reply to your comment on “${clean(d.title, 200)}”.` : `Your comment on “${clean(d.title, 200)}” is now published.`, clean(d.url, 300), "To stop these mails about this comment:"], ["Stop these mails", stop]);
    return { ok: true };
  },
};

const page = (env, title, body) => new Response(`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="robots" content="noindex"><title>${esc(title)}</title><body style="font:18px/1.5 Georgia,serif;max-width:34em;margin:3em auto;padding:0 1em"><h1>${esc(title)}</h1>${body}<p><a href="https://${esc(domain(env))}/">${esc(siteName(env))}</a></p>`, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" } });
// a link in a mail only shows a button, so that mail scanners can't press it
const button = (env, title, label) => page(env, title, `<form method="post"><button style="font:inherit;padding:.4em 1em">${label}</button></form>`);

export default {
  async fetch(req, env) {
    const url = new URL(req.url), path = url.pathname, origin = req.headers.get("Origin") || "";
    const cors = origins(env).includes(origin) ? { "Access-Control-Allow-Origin": origin, Vary: "Origin" } : {};
    const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", ...cors } });
    try {
      await q(env, "INSERT INTO calls (day, n) VALUES (?, 1) ON CONFLICT (day) DO UPDATE SET n = n + 1", today()).run();
      if (path === "/confirm") {
        const t = await hash(url.searchParams.get("t") || ""), row = await first(env, "SELECT address, confirmed FROM subs WHERE token = ?", t);
        if (!row) return page(env, "This link has expired", "<p>Please sign up again.</p>");
        if (req.method !== "POST") return button(env, "Confirm your subscription", "Subscribe me");
        if (!row.confirmed) {
          const r = await fetch("https://api.brevo.com/v3/contacts", {
            method: "POST", headers: { "api-key": env.BREVO_KEY, "content-type": "application/json" },
            body: JSON.stringify({ email: row.address, listIds: [Number(env.BREVO_LIST)], updateEnabled: true }),
          });
          if (!r.ok) return page(env, "Something went wrong", "<p>Please try again later.</p>");
          await q(env, "UPDATE subs SET confirmed = 1, address = '' WHERE token = ?", t).run();   // Brevo keeps the address from here on
        }
        return page(env, "You are subscribed", "<p>Every issue has an unsubscribe link.</p>");
      }
      if (path === "/stop") {
        if (req.method !== "POST") return button(env, "Stop mails about this comment", "Stop these mails");
        await limit(env, "stop:" + await visitor(req, env), 10, 10 * MIN);
        await hold(env, "stop", { id: url.searchParams.get("c") | 0, key: clean(url.searchParams.get("k"), 64) });
        return page(env, "Done", "<p>You won’t get more mails about that comment.</p>");
      }
      if (path.startsWith("/alerts/") || path === "/wp/alert") {
        let wp = false;
        if (path === "/wp/alert") {
          const key = req.headers.get("X-Readers-Key") || "";
          wp = /^[0-9a-f]{64}$/.test(key) && await hash(key) === env.BOX;
        } else if (req.method === "POST") {
          if (!cors["Access-Control-Allow-Origin"]) return json({ ok: false }, 403);
          if (Number(req.headers.get("Content-Length")) > MAX_BYTES) return json({ ok: false }, 413);
          await limit(env, "alert:" + await visitor(req, env), 30, 10 * MIN);
        }
        const r = await alerts(req, env, { site: `https://${domain(env)}`, contact: `mailto:contact@${domain(env)}`, wp });
        if (!r) return json({ ok: false }, 404);
        for (const [k, v] of Object.entries(cors)) r.headers.set(k, v);
        return r;
      }
      if (path.startsWith("/wp/")) {
        const key = req.headers.get("X-Readers-Key") || "";
        if (req.method !== "POST" || !WP[path] || !/^[0-9a-f]{64}$/.test(key) || await hash(key) !== env.BOX) return json({ ok: false }, 403);
        return json(await WP[path](env, await req.json().catch(() => ({})), req));
      }
      if (req.method === "GET" && path === "/thread") return json(await thread(env, url.searchParams.get("post") | 0));
      if (req.method === "GET" && path === "/poll") return json(await poll(env, clean(url.searchParams.get("id"), 40)));
      if (req.method === "GET" && path === "/search") return json(await search(env, url.searchParams));
      if (req.method === "POST" && POSTS[path]) {
        if (!cors["Access-Control-Allow-Origin"]) return json({ ok: false }, 403);
        const text = await req.text();
        if (text.length > MAX_BYTES) return json({ ok: false, error: "That is too long." }, 413);
        let d; try { d = JSON.parse(text); } catch { }
        if (!d || typeof d !== "object") return json({ ok: false }, 400);
        return json(await POSTS[path](req, env, d));
      }
      return json({ ok: false }, 404);
    } catch (e) {
      if (!(e instanceof Fail)) console.error(e.stack || e);
      return json({ ok: false, error: e instanceof Fail ? e.message : "Please try again later." }, e.status || 500);
    }
  },
};

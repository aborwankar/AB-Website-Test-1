// Optimization Detective (OD) measures real visits and sends the result to
// /wp-json/optimization-detective/v1/url-metrics:store. The static site has no WordPress, so
// that request used to fail and OD's image preloads went stale. Forward it to WordPress.
// The signed values in the page (slug, ETag, HMAC) are checked by WordPress, not here.
// Only that one route reaches this Function (see sites/prenupindia/_routes.json).
const WP_STORE = "https://wp.prenupindia.com/wp-json/optimization-detective/v1/url-metrics:store";
const MAX_BYTES = 1048576; // OD's own maxUrlMetricSize

const reply = (status, body) =>
  new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });

export async function onRequest({ request, params, next }) {
  if (params.route !== "url-metrics:store") return next();
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });
  if (request.method !== "POST") return reply(405, { code: "method_not_allowed" });

  // Browsers on this site send an Origin header equal to the site's own; refuse other sites.
  const origin = request.headers.get("origin");
  if (origin && origin !== new URL(request.url).origin) return reply(403, { code: "bad_origin" });

  const len = Number(request.headers.get("content-length") || 0);
  if (len > MAX_BYTES) return reply(413, { code: "too_large" });

  const headers = new Headers({ "content-type": request.headers.get("content-type") || "application/json" });
  const enc = request.headers.get("content-encoding");
  if (enc) headers.set("content-encoding", enc);

  const res = await fetch(WP_STORE, { method: "POST", headers, body: request.body });
  return new Response(res.body, {
    status: res.status,
    headers: { "content-type": res.headers.get("content-type") || "application/json", "cache-control": "no-store" },
  });
}

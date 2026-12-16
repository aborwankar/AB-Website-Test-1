// Stand-in for WordPress's admin-ajax.php on the static copy.
// Essential Addons for Elementor posts action=eael_get_token on every page load.
// Nothing on the static site needs the answer (forms go to Web3Forms, the post
// grids have no "load more"), so answer with an empty token instead of a 405.
// Only /wp-admin/admin-ajax.php reaches this Function (see sites/prenupindia/_routes.json).
export function onRequest({ request, params, next }) {
  if (params.file !== "admin-ajax.php") return next();
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });
  return new Response(JSON.stringify({ success: true, data: { nonce: "", token: "" } }), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

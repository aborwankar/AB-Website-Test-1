/* ID Readers - By Claude. Loaded only when a page needs it. */
(function (c) {
'use strict';
var $ = function (s, el) { return (el || document).querySelector(s); };
function h(tag, attrs) {
	var el = document.createElement(tag), i;
	for (i in attrs || {}) { if (attrs[i] === null || attrs[i] === false) continue; if (i.slice(0, 2) === 'on') el.addEventListener(i.slice(2), attrs[i]); else el.setAttribute(i, attrs[i] === true ? '' : attrs[i]); }
	for (i = 2; i < arguments.length; i++) if (arguments[i] !== null && arguments[i] !== false) el.append(arguments[i]);
	return el;
}
var store = {
	get: function (k) { try { return JSON.parse(localStorage.getItem('idr-' + k)); } catch (e) { return null; } },
	set: function (k, v) { try { v === null ? localStorage.removeItem('idr-' + k) : localStorage.setItem('idr-' + k, JSON.stringify(v)); } catch (e) {} }
};
function call(path, body) {
	return fetch(c.api + path, body ? { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify(body) } : {}).then(function (r) {
		return r.json().then(function (j) { if (!r.ok) { var e = new Error(j.error || 'Please try again later.'); e.status = r.status; throw e; } return j; });
	}, function () { throw new Error('No connection to the service. Please try again later.'); });
}
function script(src) {
	return script[src] || (script[src] = new Promise(function (ok, no) { var s = h('script', { src: src, async: true }); s.onload = ok; s.onerror = function () { delete script[src]; no(); }; document.head.append(s); }));
}
/* Cloudflare's human check, where a site key is set */
function check(box, key) {
	if (!key) return { token: function () { return ''; }, reset: function () {} };
	var holder = h('div'), id = null, token = '';
	box.append(holder);
	script('https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit').then(function () {
		id = window.turnstile.render(holder, { sitekey: key, callback: function (t) { token = t; }, 'expired-callback': function () { token = ''; } });
	});
	return { token: function () { return token; }, reset: function () { token = ''; if (id !== null) window.turnstile.reset(id); } };
}

/* ---------- Comments ---------- */
var box = $('#comments');
function comments() {
	var post = +box.getAttribute('data-post'), list = $('.idr-list', box), area = $('.idr-form', box), sort = 'old', data, replyTo = 0, widget;
	var msg = h('p', { class: 'idr-msg id-meta', role: 'status' });
	var draft = h('textarea', { rows: 5, maxlength: 1500, required: true, id: 'idr-text' });
	var replying = h('p', { class: 'id-meta' });
	function say(t) { msg.textContent = t; }
	function fail(e) { say(e.message); if (widget) widget.reset(); }

	function item(m, reply) {
		var recd = store.get('rec-' + m.id);
		var rec = h('button', { type: 'button', class: 'idr-act', 'aria-pressed': recd ? 'true' : 'false', onclick: function () {
			if (store.get('rec-' + m.id)) return;
			var b = store.get('browser') || String(Math.random()).slice(2) + Date.now();
			store.set('browser', b);
			call('/recommend', { post: post, id: m.id, browser: b }).then(function () {
				store.set('rec-' + m.id, 1); m.rec++; rec.textContent = 'Recommended (' + m.rec + ')'; rec.setAttribute('aria-pressed', 'true');
			}).catch(fail);
		} }, (recd ? 'Recommended' : 'Recommend') + (m.rec ? ' (' + m.rec + ')' : ''));
		var el = h('div', { class: 'id-cm' + (reply ? ' re' : '') },
			h('b', {}, m.name), m.badge ? h('span', { class: 'id-badge' }, m.badge) : null, m.pick ? h('span', { class: 'id-badge' }, 'Editor’s pick') : null,
			h('span', { class: 'id-meta' }, ' · ' + m.date));
		m.text.split(/\n\n+/).forEach(function (p) { el.append(h('p', { style: 'white-space:pre-line' }, p)); });
		el.append(rec);
		if (data.open) el.append(h('button', { type: 'button', class: 'idr-act', onclick: function () {
			replyTo = m.parent || m.id;
			replying.textContent = 'Replying to ' + m.name + ' ';
			replying.append(h('button', { type: 'button', class: 'idr-act', onclick: function () { replyTo = 0; replying.textContent = ''; } }, 'Cancel'));
			draft.focus(); area.scrollIntoView({ block: 'center' });
		} }, 'Reply'));
		var report = h('button', { type: 'button', class: 'idr-act', onclick: function () {
			var why = h('input', { type: 'text', maxlength: 300, 'aria-label': 'Why are you reporting this?', placeholder: 'What is wrong with it?' });
			var f = h('form', { class: 'idr-box', onsubmit: function (e) {
				e.preventDefault();
				call('/report', { post: post, id: m.id, reason: why.value }).then(function () { f.replaceWith(h('p', { class: 'id-meta' }, 'Thank you. An editor will look at it.')); }).catch(fail);
			} }, why, h('button', { type: 'submit', class: 'id-btn' }, 'Send report'));
			report.replaceWith(f); why.focus();
		} }, 'Report');
		el.append(report);
		return el;
	}
	function show() {
		var kids = {}, ids = {}, top;
		data.comments.forEach(function (m) { ids[m.id] = 1; });
		data.comments.forEach(function (m) { var p = ids[m.parent] ? m.parent : 0; (kids[p] = kids[p] || []).push(m); });
		top = (kids[0] || []).slice().sort(function (a, b) {
			return sort === 'new' ? b.ts - a.ts : sort === 'rec' ? b.rec - a.rec || a.ts - b.ts : a.ts - b.ts;
		});
		list.textContent = '';
		if (top.length > 1) {
			var sel = h('select', { onchange: function () { sort = sel.value; show(); $('select', list).focus(); } },
				h('option', { value: 'old' }, 'Oldest'), h('option', { value: 'new' }, 'Newest'), h('option', { value: 'rec' }, 'Most recommended'));
			sel.value = sort;
			list.append(h('label', { class: 'id-meta' }, 'Sort by ', sel));
		}
		(function walk(rows, reply) {
			rows.forEach(function (m) { list.append(item(m, reply)); walk(kids[m.id] || [], true); });
		})(top, false);
		$('summary', box).textContent = '💬 Comments' + (data.comments.length ? ' (' + data.comments.length + ')' : '');
		if (!top.length && data.open) list.append(h('p', { class: 'id-meta' }, 'Be the first to comment.'));
	}

	function form() {
		var me = store.get('me'), out = h('div', { class: 'idr-box' });
		area.textContent = ''; area.hidden = false;
		if (!data.open) { area.append(h('p', { class: 'id-meta' }, 'Comments on this article closed' + (data.closed ? ' on ' + data.closed : '') + '.')); return; }
		var name = h('input', { type: 'text', maxlength: 60, autocomplete: 'name', value: me ? me.name : null });
		var notify = h('input', { type: 'checkbox' });
		var holder = h('div');
		var say1 = [h('label', { for: 'idr-text' }, 'Your comment'), replying, draft];
		var privacy = h('p', { class: 'id-meta' }); privacy.append($('.idr-privacy', box).content.cloneNode(true));
		var f = h('form', { class: 'idr-box', onsubmit: function (e) {
			e.preventDefault();
			if (!me) { say('Please sign in first.'); return; }
			say('Sending…');
			call('/comment', { token: me.token, post: post, parent: replyTo, text: draft.value, name: name.value, notify: notify.checked, turnstile: widget.token() }).then(function () {
				draft.value = ''; replyTo = 0; replying.textContent = ''; widget.reset();
				say('Thank you. Your comment will appear once an editor has approved it.');
			}).catch(function (err) { if (err.status === 401) { store.set('me', null); form(); } fail(err); });
		} });
		say1.forEach(function (n) { f.append(n); });
		if (me) {
			f.append(h('label', {}, 'Name shown', name));
			if (data.email) f.append(h('label', { class: 'idr-check' }, notify, 'Mail me when it is published or answered'));
			f.append(holder, h('button', { type: 'submit', class: 'id-btn solid' }, 'Post comment'));
			f.append(h('button', { type: 'button', class: 'idr-act', onclick: function () { store.set('me', null); form(); } }, 'Sign out'));
			out.append(f);
		} else {
			out.append(f, signin(holder));
		}
		out.append(msg, privacy);
		area.append(out);
		widget = check(holder, data.turnstile);
	}
	function signedIn(r) { store.set('me', { token: r.token, name: r.name }); say(''); form(); }
	function signin(holder) {
		var wrap = h('div', { class: 'idr-box' }, h('b', {}, 'Sign in to post'));
		if (data.google) {
			var g = h('div');
			var start = h('button', { type: 'button', class: 'id-btn', onclick: function () {
				script('https://accounts.google.com/gsi/client').then(function () {
					window.google.accounts.id.initialize({ client_id: data.google, callback: function (r) { call('/auth/google', { credential: r.credential }).then(signedIn).catch(fail); } });
					start.remove();
					window.google.accounts.id.renderButton(g, { type: 'standard', size: 'large', text: 'signin_with' });
				}, function () { say('Google sign-in couldn’t load.'); });
			} }, 'Sign in with Google');
			wrap.append(start, g);
		}
		if (data.email) {
			var name = h('input', { type: 'text', maxlength: 60, required: true, autocomplete: 'name' });
			var email = h('input', { type: 'email', maxlength: 100, required: true, autocomplete: 'email' });
			var code = h('input', { type: 'text', inputmode: 'numeric', maxlength: 6, autocomplete: 'one-time-code' });
			var step = h('label', { hidden: true }, '6-digit code from your mail', code);
			var btn = h('button', { type: 'submit', class: 'id-btn' }, 'Mail me a code');
			var sent = false;
			email.addEventListener('input', function () { sent = false; step.hidden = true; btn.textContent = 'Mail me a code'; });
			wrap.append(h('form', { class: 'idr-box', onsubmit: function (e) {
				e.preventDefault();
				say('One moment…');
				if (!sent) {
					call('/auth/code', { email: email.value, turnstile: widget.token() }).then(function () {
						sent = true; step.hidden = false; btn.textContent = 'Sign in'; widget.reset(); say('Code sent. Check your mail.'); code.focus();
					}).catch(fail);
				} else {
					call('/auth/verify', { email: email.value, code: code.value.trim(), name: name.value }).then(signedIn).catch(fail);
				}
			} }, h('label', {}, data.google ? 'Or by email: your name' : 'Your name', name), h('label', {}, 'Email', email), step, holder, btn));
		}
		if (!data.google && !data.email) wrap.append(h('p', { class: 'id-meta' }, 'Sign-in isn’t switched on yet.'));
		return wrap;
	}

	var loaded = false;
	function load() {
		if (loaded || !box.open) return;
		loaded = true;
		var wait = h('p', { class: 'id-meta', role: 'status' }, 'Loading…');
		list.after(wait);
		call('/thread?post=' + post).then(function (d) { data = d; wait.remove(); show(); form(); }).catch(function () {
			loaded = false; wait.textContent = 'Comments are unavailable just now. Please try again later.';
			setTimeout(function () { box.addEventListener('toggle', function () { wait.remove(); }, { once: true }); });
		});
	}
	box.addEventListener('toggle', load);
	load();
}
if (box) comments();

/* ---------- Polls ---------- */
Array.prototype.forEach.call(document.querySelectorAll('.idr-poll'), function (el) {
	var id = el.getAttribute('data-poll'), closes = +el.getAttribute('data-closes'), day = el.getAttribute('data-day');
	var area = $('.idr-a', el), note = $('.idr-n', el), buttons = area.querySelectorAll('button');
	var texts = Array.prototype.map.call(buttons, function (b) { return b.textContent; });
	var mine = store.get('poll-' + id), shut = closes && Date.now() > closes;
	function results(r) {
		var total = r.counts.reduce(function (a, b) { return a + b; }, 0);
		area.textContent = '';
		texts.forEach(function (t, i) {
			var pc = total ? Math.round(100 * r.counts[i] / total) : 0;
			area.append(h('div', { class: 'idr-r' + (mine === i ? ' me' : '') }, h('i', { style: 'width:' + pc + '%' }),
				h('span', {}, t + (mine === i ? ' ✓' : '')), h('span', {}, pc + '%')));
		});
		note.textContent = total + (total === 1 ? ' vote' : ' votes') + (day ? (r.open ? ' · Closes ' : ' · Closed ') + day : '');
	}
	function fail(e) { note.textContent = e.message; }
	if (mine !== null || shut) { call('/poll?id=' + id).then(results).catch(fail); return; }
	Array.prototype.forEach.call(buttons, function (b, i) {
		b.disabled = false;
		b.addEventListener('click', function () {
			var browser = store.get('browser') || String(Math.random()).slice(2) + Date.now();
			store.set('browser', browser);
			Array.prototype.forEach.call(buttons, function (x) { x.disabled = true; });
			call('/vote', { poll: id, choice: i, browser: browser }).then(function (r) {
				mine = i; store.set('poll-' + id, i); results(r);
			}).catch(function (e) { fail(e); Array.prototype.forEach.call(buttons, function (x) { x.disabled = false; }); });
		});
	});
});

/* ---------- Forms and newsletter ---------- */
var forms = document.querySelectorAll('.idr-f');
if (forms.length) call('/thread?post=0').catch(function () { return {}; }).then(function (cfg) {
	forms.forEach(function (f) {
		var holder = h('div'), msg = $('.idr-msg', f), widget = null;
		$('button', f).before(holder);
		f.addEventListener('focusin', function () { widget = widget || check(holder, cfg.turnstile); });
		f.addEventListener('submit', function (e) {
			e.preventDefault();
			widget = widget || check(holder, cfg.turnstile);
			var d = { type: f.getAttribute('data-type'), page: location.href, turnstile: widget.token() };
			new FormData(f).forEach(function (v, k) { d[k] = v; });
			var news = d.type === 'newsletter';
			msg.textContent = 'Sending…';
			call(news ? '/subscribe' : '/form', d).then(function () {
				f.reset(); widget.reset();
				msg.textContent = news ? 'Check your mail and press the link to confirm.' : 'Thank you. It has reached the editor.';
			}).catch(function (err) { msg.textContent = err.message; widget.reset(); });
		});
	});
});

/* ---------- Search ---------- */
var q = new URLSearchParams(location.search), main = $('main');
if (q.has('s') && q.get('s').trim() && main) {
	var results = h('ul', { class: 'id-list' }), note = h('p', { class: 'id-meta', role: 'status' }, 'Searching…');
	var old = $('.id-search', main), head = [h('h1', {}, 'Search')];
	if (!old) { old = h('form', { class: 'id-search', role: 'search', action: '/' }, h('input', { type: 'search', name: 's', 'aria-label': 'Search' }), h('button', { class: 'id-btn solid' }, 'Search')); }
	Array.prototype.forEach.call(old.elements, function (el) { if (el.name && q.has(el.name)) el.value = q.get(el.name); });
	main.textContent = '';
	main.append(head[0], old, note, results);
	var draw = function (rows, text) {
		note.textContent = text || (rows.length ? rows.length + (rows.length === 30 ? ' best matches' : ' found') : 'Nothing found.');
		rows.forEach(function (r) {
			results.append(h('li', {}, h('div', {}, h('a', { href: r.url }, r.title), h('div', { class: 'id-meta' }, new Date(r.date + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })), r.text ? h('p', {}, r.text) : null)));
		});
	};
	call('/search?' + q.toString()).then(function (d) { draw(d.items); }).catch(function () {
		fetch(c.titles).then(function (r) { return r.json(); }).then(function (all) {
			var words = q.get('s').toLowerCase().split(/\s+/);
			draw(all.filter(function (a) { return words.every(function (w) { return a[0].toLowerCase().indexOf(w) > -1; }) && (!q.get('year') || a[2].slice(0, 4) === q.get('year')); }).slice(0, 30)
				.map(function (a) { return { title: a[0], url: a[1], date: a[2] }; }), 'Full search is unavailable just now; these titles match.');
		}).catch(function () { note.textContent = 'Search is unavailable just now. Please try again later.'; });
	});
}
})(window.idr);

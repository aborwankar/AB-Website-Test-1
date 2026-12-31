/* The Cover. Plain script, no library. */
(function () {
'use strict';
var d = document, root = d.documentElement;
var $ = function (s, r) { return (r || d).querySelector(s); };
var $$ = function (s, r) { return Array.prototype.slice.call((r || d).querySelectorAll(s)); };
var still = matchMedia('(prefers-reduced-motion: reduce)');
var get = function (k, f) { try { return JSON.parse(localStorage.getItem(k)) || f; } catch (e) { return f; } };
var put = function (k, v) { try { localStorage.setItem(k, typeof v === 'string' ? v : JSON.stringify(v)); } catch (e) {} };
var say = function (t) { var o = $('#say'); if (!o) return; o.textContent = t; o.classList.add('on'); clearTimeout(say.t); say.t = setTimeout(function () { o.classList.remove('on'); }, 3600); };

// the small header appears once the big one has scrolled away
var top = $('.top'), bar = $('.bar');
if (top && bar) new IntersectionObserver(function (e) { bar.classList.toggle('on', !e[0].isIntersecting); }).observe(top);
// sections rise a little as they arrive; they are visible without this
if (!still.matches) {
	var ro = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); ro.unobserve(e.target); } }); }, { rootMargin: '0px 0px -8% 0px' });
	$$('.rise').forEach(function (e) { if (e.getBoundingClientRect().top > innerHeight) { e.classList.add('wait'); ro.observe(e); } });
}
// web app and alerts: only the public copy has these files, the editing copy at wp. does not
if (!/^wp\./.test(location.hostname)) {
	[['manifest', '/indusdictum.webmanifest'], ['apple-touch-icon', '/icons/apple-touch-icon.png']].forEach(function (l) { var n = d.createElement('link'); n.rel = l[0]; n.href = l[1]; d.head.appendChild(n); });
	if (navigator.serviceWorker) navigator.serviceWorker.register('/sw.js').catch(function () {});
}
var form = $('form[data-alerts]'), mod, api = (window.idr || {}).api;
var load = function () { return mod ? Promise.resolve(mod) : import('/alerts.js?v=1').then(function (m) { return (mod = m); }); };
var msg = function (t) { $('[data-alerts-msg]').textContent = t; };
var topics = function (p) {
	var t = p.all ? ['all'] : [];
	if (p.writers) get('idFollow', []).slice(0, 20).forEach(function (s) { t.push('writer:' + s); });
	if (p.replies) get('idRead', []).slice(0, 29).forEach(function (n) { t.push('reply:' + n); });
	return t;
};
// tell the service again after a reader follows a writer or reads another essay
var resync = function () {
	var p = get('idAlerts', null);
	if (p) load().then(function (m) { if (window.Notification && Notification.permission === 'granted') return topics(p).length ? m.on(api, topics(p)) : m.off(api); }).catch(function () {});
};
var panel = function () {
	var p = get('idAlerts', null);
	$('[data-alerts-off]').hidden = !p;
	$('[type=submit]', form).textContent = p ? 'Save choices' : 'Turn on alerts';
	load().then(function (m) { if (m.state() !== 'ready') msg(m.words[m.state()]); }).catch(function () {});
};
var follows = function () {
	$$('[data-follow]').forEach(function (b) {
		var on = get('idFollow', []).indexOf(b.dataset.follow) > -1;
		$('span', b).textContent = on ? 'Following' : 'Follow this writer';
		b.setAttribute('aria-pressed', on);
	});
};
if (form) {
	var boxes = form.elements, was = get('idAlerts', null);
	if (was) ['all', 'writers', 'replies'].forEach(function (k) { boxes[k].checked = !!was[k]; });
	follows();
	var post = (window.idr || {}).post, read = get('idRead', []);
	if (post && read[0] !== post) {
		put('idRead', [post].concat(read.filter(function (n) { return n !== post; })).slice(0, 50));
		if (was && was.replies) resync();
	}
	var fail = function (e) { msg(e instanceof TypeError ? 'That didn’t work. Please try again.' : e.message); };
	var stop = function () { return load().then(function (m) { return m.off(api); }).then(function () { put('idAlerts', null); panel(); msg('Alerts are off.'); }, fail); };
	$('[data-alerts-off]').addEventListener('click', stop);
	form.addEventListener('submit', function (e) {
		e.preventDefault();
		var p = { all: boxes.all.checked, writers: boxes.writers.checked, replies: boxes.replies.checked };
		if (!p.all && !p.writers && !p.replies) return void stop();
		if (!topics(p).length) return msg(p.writers ? 'Follow a writer first: the button is under each essay.' : 'Read an essay first, then switch this on.');
		// loaded when the panel opened, so the browser still sees this as the reader's own press
		if (!mod) return void load().then(function () { msg('Press the button once more.'); }, fail);
		mod.on(api, topics(p)).then(function () { put('idAlerts', p); panel(); msg('Alerts are on.'); }, fail);
	});
}

$$('dialog').forEach(function (g) { g.addEventListener('click', function (e) { if (e.target === g || e.target.closest('[data-close]')) g.close(); }); });

// essay: reading progress, save, listen
var text = $('.text'), tools = $('.tools'), speech = window.speechSynthesis;
if (text) {
	var prog = function () { var r = text.getBoundingClientRect(); root.style.setProperty('--p', Math.min(1, Math.max(0, (innerHeight * .6 - r.top) / r.height))); };
	addEventListener('scroll', prog, { passive: true });
	prog();
}
$$('[data-act=listen]').forEach(function (b) { b.hidden = !speech; });
// desktop: once the cover has scrolled away, a small copy of it stays beside the essay
var hero = $('.art .cover');
if (hero && text && $('h1', hero)) {
	var wrap = d.createElement('div'), side = d.createElement('aside'), card = d.createElement('a');
	wrap.className = 'reading';
	side.className = 'stick';
	card.href = '#';
	card.setAttribute('aria-label', 'Back to the cover');
	card.style.cssText = hero.style.cssText;
	var art = $('canvas, img', hero), mini = art && d.createElement(art.tagName);
	if (mini) { mini.setAttribute('aria-hidden', 'true'); card.appendChild(mini); }
	if (mini && art.tagName === 'IMG') { mini.alt = ''; mini.style.filter = art.style.filter; card.className = 'photo'; }
	var line = function (tag, t) { var e = d.createElement(tag); e.textContent = t; card.appendChild(e); };
	line('b', $('h1', hero).textContent);
	line('small', (($('.by a', hero) || {}).textContent || ''));
	card.addEventListener('click', function (e) { e.preventDefault(); scrollTo({ top: 0, behavior: still.matches ? 'auto' : 'smooth' }); });
	text.parentNode.insertBefore(wrap, text);
	side.appendChild(card);
	wrap.appendChild(side);
	wrap.appendChild(text);
	new IntersectionObserver(function (es) {
		var e = es[es.length - 1], on = !e.isIntersecting && e.boundingClientRect.top < 0;
		if (on && mini) {
			if (art.tagName === 'IMG') mini.src = art.currentSrc || art.src;
			else if (art.width) { mini.width = art.width; mini.height = art.height; mini.getContext('2d').drawImage(art, 0, 0); }
		}
		wrap.classList.toggle('stuck', on);
	}, { rootMargin: '-60px 0px 0px 0px' }).observe(hero);
}

var here = tools && { u: location.pathname, t: (($('h1') || {}).textContent || '').trim() };
var isSaved = function () { return get('idSaved', []).some(function (s) { return s.u === here.u; }); };
var mark = function () {
	var b = $('[data-act=save]', tools), s = isSaved();
	$('span', b).textContent = s ? 'Saved' : 'Save';
	b.setAttribute('aria-pressed', s);
};
if (tools) mark();
var reading = function (on) { $$('[data-act=listen]').forEach(function (b) { $('span', b).textContent = on ? 'Stop' : 'Listen'; b.setAttribute('aria-pressed', on); }); };
function listen() {
	if (speech.speaking) { speech.cancel(); reading(false); return; }
	var parts = [here.t];
	$$('.text>p,.text>ul li,.text>ol li,.text>h2,.text>h3,.text blockquote p,.text .wp-block-group p').forEach(function (e) { parts.push(e.textContent); });
	// long single utterances stop part way in some browsers
	parts.filter(Boolean).forEach(function (t, i, all) {
		var u = new SpeechSynthesisUtterance(t);
		u.lang = 'en-IN';
		if (i === all.length - 1) u.onend = function () { reading(false); };
		speech.speak(u);
	});
	reading(true);
}
addEventListener('pagehide', function () { if (speech) speech.cancel(); });

var copy = function (t, done) { navigator.clipboard.writeText(t).then(function () { say(done); }, function () { say('Couldn’t copy. Select the address bar instead.'); }); };
var shares = $('.shares');
var closeShares = function () { if (shares && !shares.hidden) { shares.hidden = true; $('[data-act=share]').setAttribute('aria-expanded', false); } };
addEventListener('keydown', function (e) { if (e.key === 'Escape') closeShares(); });

d.addEventListener('click', function (e) {
	var t = e.target.closest('[data-follow],[data-open],[data-display],[data-shelf],[data-act],[data-say-share],[data-yt],a[href="#comments"]');
	if (!e.target.closest('.shares,[data-act=share]')) closeShares();
	if (!t) return;
	if (t.dataset.follow) {
		var f1 = t.dataset.follow, fl = get('idFollow', []), add = fl.indexOf(f1) < 0, p = get('idAlerts', null);
		put('idFollow', add ? [f1].concat(fl).slice(0, 20) : fl.filter(function (s) { return s !== f1; }));
		follows();
		if (p) { if (add) { p.writers = true; put('idAlerts', p); form.elements.writers.checked = true; } resync(); }
		else if (add && form) { form.elements.all.checked = false; form.elements.writers.checked = true; panel(); $('#alerts').showModal(); }
	} else if (t.dataset.open) {
		var g = d.getElementById(t.dataset.open);
		if (g) g.showModal();
		if (g && g.id === 'alerts') panel();
	} else if (t.hasAttribute('data-display')) {
		t.closest('dialog').close();
		$('.idc-dp').click(); // the display menu (a snippet) opens beside this button
	} else if (t.dataset.shelf) {
		var s = $('.shelf', t.closest('.shelfsec'));
		s.scrollBy({ left: t.dataset.shelf * s.clientWidth * .7, behavior: still.matches ? 'auto' : 'smooth' });
	} else if (t.dataset.yt) {
		e.preventDefault();
		var f = d.createElement('iframe');
		f.src = 'https://www.youtube-nocookie.com/embed/' + t.dataset.yt + '?autoplay=1';
		f.allow = 'autoplay; encrypted-media; picture-in-picture';
		f.allowFullscreen = true;
		f.title = 'Video';
		f.className = 'id-video';
		t.parentNode.replaceWith(f);
	} else if (t.hasAttribute('data-say-share')) {
		var line = t.getAttribute('data-say-share');
		if (navigator.share) navigator.share({ text: line }).catch(function () {});
		else copy(line, 'Copied: sentence, writer and link');
	} else if (t.getAttribute('href') === '#comments') {
		var c = d.getElementById('comments');
		if (c) c.open = true;
	} else {
		var a = t.dataset.act;
		if (a === 'share') {
			if (navigator.share) navigator.share({ title: here.t, url: location.href }).catch(function () {});
			else { shares.hidden = !shares.hidden; t.setAttribute('aria-expanded', !shares.hidden); }
		}
		if (a === 'copy') copy(location.href, 'Link copied');
		if (a === 'print') print();
		if (a === 'size') {
			// three sizes; idFs keeps the reader's choice as before
			var sizes = ['', '22', '24'], now = root.style.getPropertyValue('--id-fs').replace('px', '');
			var i = (+now >= 24 ? 2 : +now > 20 ? 1 : 0), n = sizes[(i + 1) % 3];
			if (n) root.style.setProperty('--id-fs', n + 'px'); else root.style.removeProperty('--id-fs');
			put('idFs', n);
			say(['Text size: normal', 'Text size: large', 'Text size: largest'][(i + 1) % 3]);
		}
		if (a === 'listen') listen();
		if (a === 'save') {
			var list = get('idSaved', []), keep = {};
			try { keep = JSON.parse(tools.dataset.keep); } catch (x) {}
			keep.u = here.u; keep.t = here.t;
			put('idSaved', isSaved() ? list.filter(function (s) { return s.u !== here.u; }) : [keep].concat(list).slice(0, 100));
			mark();
		}
	}
});

// the saved page shows covers again
var out = $('[data-saved]'), saved = get('idSaved', []);
if (out && saved.length) {
	var el = function (tag, cls, txt) { var n = d.createElement(tag); if (cls) n.className = cls; if (txt) n.textContent = txt; return n; };
	out.textContent = '';
	out.className = 'covers';
	saved.forEach(function (s) {
		var li = el('li', 'saved'), a = el('a'), face = el('span', 'face'), p = el('p', '', s.w);
		a.href = s.u;
		face.style.setProperty('--d', /^#[0-9a-f]{6}$/i.test(s.d) ? s.d : '#2b070c');
		if (s.i) { var img = el('img'); img.src = s.i; img.alt = ''; img.loading = 'lazy'; face.appendChild(img); }
		face.appendChild(el('span', 'wm'));
		face.appendChild(el('h3', '', s.t));
		p.appendChild(el('small', '', s.m));
		a.appendChild(face); a.appendChild(p); li.appendChild(a); out.appendChild(li);
	});
}
})();

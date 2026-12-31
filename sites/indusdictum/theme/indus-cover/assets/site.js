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
$$('dialog').forEach(function (g) { g.addEventListener('click', function (e) { if (e.target === g || e.target.closest('[data-close]')) g.close(); }); });

// essay: reading progress, save, listen
var text = $('.text'), tools = $('.tools'), speech = window.speechSynthesis;
if (text) {
	var prog = function () { var r = text.getBoundingClientRect(); root.style.setProperty('--p', Math.min(1, Math.max(0, (innerHeight * .6 - r.top) / r.height))); };
	addEventListener('scroll', prog, { passive: true });
	prog();
}
$$('[data-act=listen]').forEach(function (b) { b.hidden = !speech; });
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
	var t = e.target.closest('[data-open],[data-display],[data-shelf],[data-act],[data-say-share],[data-yt],a[href="#comments"]');
	if (!e.target.closest('.shares,[data-act=share]')) closeShares();
	if (!t) return;
	if (t.dataset.open) {
		var g = d.getElementById(t.dataset.open);
		if (g) g.showModal();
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

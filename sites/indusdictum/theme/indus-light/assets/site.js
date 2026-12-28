(function () {
	'use strict';
	var d = document, root = d.documentElement, store = window.localStorage;
	var get = function (k, f) { try { return JSON.parse(store.getItem(k)) || f; } catch (e) { return f; } };
	var put = function (k, v) { try { store.setItem(k, typeof v === 'string' ? v : JSON.stringify(v)); } catch (e) {} };

	// header: the wordmark shrinks, then the small ID and the sections share one row
	var stick = d.querySelector('.id-stick');
	if (stick) {
		var wrap = stick.closest('header') || stick, tick = function () {
			var p = Math.min(1, Math.max(0, -wrap.getBoundingClientRect().top / 48));
			stick.style.setProperty('--p', p);
			stick.classList.toggle('mini', p >= 1);
		};
		addEventListener('scroll', tick, { passive: true });
		tick();
	}

	var speech = window.speechSynthesis;
	d.querySelectorAll('[data-act=share]').forEach(function (b) { b.hidden = !navigator.share; });
	d.querySelectorAll('[data-act=listen]').forEach(function (b) { b.hidden = !speech; });
	var tools = d.querySelector('.id-tools');
	var here = tools && { u: location.pathname, t: (d.querySelector('h1') || {}).textContent };
	var isSaved = function () { return get('idSaved', []).some(function (s) { return s.u === here.u; }); };
	var mark = function () {
		var b = tools.querySelector('[data-act=save]'), s = isSaved();
		b.textContent = s ? 'Saved ✓' : 'Save';
		b.setAttribute('aria-pressed', s);
	};
	if (tools) mark();

	function listen(btn) {
		if (speech.speaking) { speech.cancel(); btn.textContent = '▶ Listen'; btn.setAttribute('aria-pressed', false); return; }
		var parts = [here.t];
		d.querySelectorAll('.id-body p,.id-body li,.id-body h2,.id-body h3').forEach(function (e) { parts.push(e.textContent); });
		// long single utterances stop part way in some browsers
		parts.filter(Boolean).forEach(function (t, i, all) {
			var u = new SpeechSynthesisUtterance(t);
			u.lang = 'en-IN';
			if (i === all.length - 1) u.onend = function () { btn.textContent = '▶ Listen'; };
			speech.speak(u);
		});
		btn.textContent = '■ Stop';
		btn.setAttribute('aria-pressed', true);
	}
	addEventListener('pagehide', function () { if (speech) speech.cancel(); });

	d.addEventListener('click', function (e) {
		var t = e.target.closest('[data-dark],[data-act],[data-yt]');
		if (!t) return;
		if (t.hasAttribute('data-dark')) {
			put('idDark', root.classList.toggle('id-dark') ? '1' : '0');
		} else if (t.dataset.yt) {
			e.preventDefault();
			var f = d.createElement('iframe');
			f.src = 'https://www.youtube-nocookie.com/embed/' + t.dataset.yt + '?autoplay=1';
			f.allow = 'autoplay; encrypted-media; picture-in-picture';
			f.allowFullscreen = true;
			f.title = 'Video';
			f.className = 'id-video';
			t.parentNode.replaceWith(f);
		} else {
			var a = t.dataset.act;
			if (a === 'share') navigator.share({ title: here.t, url: location.href }).catch(function () {});
			if (a === 'copy') navigator.clipboard.writeText(location.href).then(function () { t.textContent = 'Copied ✓'; });
			if (a === 'print') print();
			if (a === 'bigger' || a === 'smaller') {
				var n = parseInt(root.style.getPropertyValue('--id-fs'), 10) || 18;
				n = Math.min(24, Math.max(16, n + (a === 'bigger' ? 2 : -2)));
				root.style.setProperty('--id-fs', n + 'px');
				put('idFs', String(n));
			}
			if (a === 'listen') listen(t);
			if (a === 'save') {
				var list = get('idSaved', []);
				put('idSaved', isSaved() ? list.filter(function (s) { return s.u !== here.u; }) : [here].concat(list).slice(0, 100));
				mark();
			}
		}
	});

	var out = d.querySelector('[data-saved]'), saved = get('idSaved', []);
	if (out && saved.length) {
		out.textContent = '';
		saved.forEach(function (s) {
			var li = d.createElement('li'), a = d.createElement('a');
			a.href = s.u; a.textContent = s.t;
			li.appendChild(a); out.appendChild(li);
		});
	}
})();

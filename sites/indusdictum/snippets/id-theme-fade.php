<?php
// ID Theme Fade - By Claude
// Display menu (Light, Dark, Black) and 0.3 s fade. First visit follows the device's light/dark setting.
add_action( 'wp_head', function () {
	?>
<style>
html:root.id-dark.id-black{--wp--preset--color--base:#000;--wp--preset--color--contrast:#e8e6e1;--wp--preset--color--muted:#9a958e;--wp--preset--color--line:#262626;--wp--preset--color--tint:#0d0d0d}
.id-dp{position:fixed;z-index:100000;width:248px;padding:14px;border:1px solid var(--id-line);border-radius:12px;background:var(--wp--preset--color--base);color:var(--id-ink);box-shadow:0 10px 30px #0004;font:14px/1.4 system-ui,sans-serif;text-align:left}
.id-dp[hidden]{display:none}
.id-dp b{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--id-mute);margin:0 0 8px}
.id-dp .seg{display:flex;gap:4px;padding:3px;border:1px solid var(--id-line);border-radius:30px}
.id-dp .seg button{flex:1;border:0;border-radius:30px;padding:8px 0;background:none;color:inherit;cursor:pointer;font:600 13px system-ui,sans-serif}
.id-dp .seg button[aria-pressed=true]{background:var(--id-ink);color:var(--wp--preset--color--base)}
::view-transition-old(root),::view-transition-new(root){animation-duration:.3s;animation-timing-function:ease}
</style>
<script>
/* before the page paints: the saved choice, or the device's light/dark setting on a first visit; paper on */
(function(c){var s={};try{s=localStorage}catch(e){}var d=s.idDark;c.toggle('id-dark',d==='1'||(!d&&matchMedia('(prefers-color-scheme: dark)').matches));c.toggle('id-black',d==='1'&&s.idBlack==='1');c.toggle('nopaper',s.idPaper==='0')})(document.documentElement.classList)
</script>
	<?php
}, 99 );
add_action( 'wp_footer', function () {
	?>
<script>
/* display menu behind the header's theme button */
(function(){
	var r=document.documentElement,btn=null,s;
	function get(k){try{return localStorage.getItem(k)}catch(e){return null}}
	function put(k,v){try{localStorage.setItem(k,v)}catch(e){}}
	var sys=matchMedia('(prefers-color-scheme: dark)');
	function read(){var d=get('idDark'),dark=d==='1'||(!d&&sys.matches);s={t:!dark?'light':d==='1'&&get('idBlack')==='1'?'black':'dark',paper:get('idPaper')!=='0'}}
	var p=document.createElement('div');
	p.className='id-dp';p.hidden=true;p.setAttribute('role','dialog');p.setAttribute('aria-label','Display');
	p.innerHTML='<b>Theme</b><div class="seg"><button type="button" data-t="light">Light</button><button type="button" data-t="dark">Dark</button><button type="button" data-t="black">Black</button></div>';
	document.body.appendChild(p);
	function draw(){
		r.classList.toggle('id-dark',s.t!=='light');r.classList.toggle('id-black',s.t==='black');r.classList.toggle('nopaper',!s.paper);
		p.querySelectorAll('[data-t]').forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-t')===s.t)});
	}
	function fade(){if(document.startViewTransition&&!matchMedia('(prefers-reduced-motion: reduce)').matches)document.startViewTransition(draw);else draw()}
	function close(){p.hidden=true;if(btn)btn.setAttribute('aria-expanded','false')}
	read();draw();
	document.querySelectorAll('[data-dark]').forEach(function(b){b.setAttribute('aria-label','Display settings');b.setAttribute('title','Display settings');b.setAttribute('aria-expanded','false')});
	addEventListener('click',function(e){
		var t=e.target.closest&&e.target.closest('[data-dark]');
		if(t){
			e.stopPropagation();
			if(!p.hidden&&btn===t){close();return}
			close();btn=t;var b=t.getBoundingClientRect();
			p.style.top=b.bottom+8+'px';p.style.right=Math.max(8,r.clientWidth-b.right)+'px';
			p.hidden=false;t.setAttribute('aria-expanded','true');return;
		}
		var c=e.target.closest('.id-dp [data-t]');
		if(c){s.t=c.getAttribute('data-t');put('idDark',s.t==='light'?'0':'1');put('idBlack',s.t==='black'?'1':'0');fade();return}
		if(!e.target.closest('.id-dp'))close();
	},true);
	addEventListener('keydown',function(e){if(e.key==='Escape'&&!p.hidden){close();btn.focus()}});
	addEventListener('scroll',close,{passive:true});
	addEventListener('pageshow',function(){read();draw()});
	if(sys.addEventListener)sys.addEventListener('change',function(){read();draw()});
})();
</script>
	<?php
}, 99 );

<?php
// DN Paper and Theme Fade - By Claude
// Newsprint background (tiles in snippets/paper, uploaded to the Media Library) and the light/dark fade.
add_action( 'wp_head', function () {
	?>
<style>
html:root{--wp--preset--color--base:#f3f0e9;--paper:url("/wp-content/uploads/2026/12/dn-newsprint-light.webp")}
html:root.id-dark{--wp--preset--color--base:#171613;--paper:url("/wp-content/uploads/2026/12/dn-newsprint-dark.webp")}
html{background:var(--wp--preset--color--base) var(--paper) 0 0/1080px repeat}
html body{background:transparent!important}
.id-stick>*,.id-stick.mini .id-nav,.id-stick.mini::before{background-image:var(--paper);background-size:1080px}
.id-stick.mini .id-mast{background-image:none}
::view-transition-old(root),::view-transition-new(root){animation-duration:.3s;animation-timing-function:ease}
</style>
	<?php
}, 99 );
add_action( 'wp_footer', function () {
	?>
<script>
/* 0.3 s cross-fade when switching light and dark */
addEventListener('click',function(e){
	var t=e.target.closest&&e.target.closest('[data-dark]');
	if(!t||!document.startViewTransition||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
	e.stopPropagation();
	document.startViewTransition(function(){
		var on=document.documentElement.classList.toggle('id-dark');
		try{localStorage.setItem('idDark',on?'1':'0')}catch(x){}
	});
},true);
</script>
	<?php
}, 99 );

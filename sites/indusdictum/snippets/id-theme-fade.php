<?php
// ID Theme Fade - By Claude
add_action( 'wp_footer', function () {
	?>
<style>::view-transition-old(root),::view-transition-new(root){animation-duration:.3s;animation-timing-function:ease}</style>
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

<?php
/**
 * DN Indus Dictum Essay - By Claude
 * The front page's "From Indus Dictum" strip shows that site's cover essay, large.
 * Built in from https://indusdictum.com/latest-essay.json; the page reads it again in the reader's browser.
 * If it can't be read, the last one built stays (or the strip as the theme has it).
 */
defined( 'ABSPATH' ) || exit;

function dn_essay() {
	static $e = null;
	if ( null !== $e ) {
		return $e;
	}
	$e = get_transient( 'dn_essay' );
	if ( ! $e ) {
		$r   = wp_remote_get( 'https://indusdictum.com/latest-essay.json', array( 'timeout' => 8 ) );
		$new = is_wp_error( $r ) || 200 !== wp_remote_retrieve_response_code( $r ) ? null : json_decode( wp_remote_retrieve_body( $r ), true );
		if ( ! empty( $new['title'] ) && ! empty( $new['url'] ) ) {
			update_option( 'dn_essay_last', $new, false );
			$e = $new;
		} else {
			$e = get_option( 'dn_essay_last', array() );
		}
		set_transient( 'dn_essay', $e, 5 * MINUTE_IN_SECONDS );
	}
	return $e;
}

add_filter( 'render_block_core/group', function ( $html, $block ) {
	if ( 'section' !== ( $block['attrs']['tagName'] ?? '' ) || false === strpos( $html, 'href="https://indusdictum.com/">From Indus Dictum' ) || ! dn_essay() ) {
		return $html;
	}
	$head = strstr( $html, '</h2>', true ) . '</h2>';
	ob_start();
	?>
<style>@font-face{font-family:dn-caslon;src:url(https://indusdictum.com/wp-content/themes/indus-cover/assets/fonts/caslon.woff2) format('woff2');font-display:swap}.dn-e{display:flex;margin-top:14px;color:#fbf3f1;background:#7a1530;text-decoration:none!important}.dn-e .art{display:block;flex:1.1;min-height:340px;position:relative}.dn-e .art>*{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.dn-e .say{display:block;flex:1;padding:40px;align-self:center}.dn-e strong{display:block;font:400 52px/1.04 dn-caslon,Georgia,serif;margin:0 0 18px;color:#fff}.dn-e .sum{display:block;font-size:17px;line-height:1.55;margin:0 0 18px}.dn-e small{display:block;font-size:13px;opacity:.8;margin-bottom:20px}.dn-e u{text-underline-offset:6px;font-size:15px}@media(max-width:700px){.dn-e{display:block}.dn-e .art{min-height:210px}.dn-e .say{padding:22px}.dn-e strong{font-size:38px}}</style>
<a class="dn-e" data-essay href=""><span class="art cover"></span><span class="say"><strong></strong><span class="sum"></span><small></small><u>Read the essay on Indus Dictum ↗</u></span></a>
<script>(function(a,built){function show(e){var art=a.querySelector('.art'),p=e.art||{},el;a.href=e.url;a.style.background=e.ground;a.querySelector('strong').textContent=e.title;a.querySelector('.sum').textContent=e.summary;a.querySelector('small').textContent=e.writer+(e.minutes?' · '+e.minutes+' minutes':'');art.textContent='';var s=function(){if(!/^https:\/\/indusdictum\.com\//.test(p.js||''))return;var n=document.createElement('script');n.src=p.js;document.body.appendChild(n)};
if(p.kind==='photo'){el=new Image();el.alt='';el.src=p.img;if(p.dye&&p.dye.length===3){var svg='<svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="dn-dye" color-interpolation-filters="sRGB"><feColorMatrix values=".245 .822 .083 0 -.075 .245 .822 .083 0 -.075 .245 .822 .083 0 -.075 0 0 0 1 0"/><feComponentTransfer>'+['R','G','B'].map(function(c,i){return '<feFunc'+c+' type="table" tableValues="'+p.dye[i].replace(/[^0-9. ]/g,'')+'"/>'}).join('')+'</feComponentTransfer></filter></svg>';a.insertAdjacentHTML('afterend',svg);el.style.filter='url(#dn-dye)'}art.appendChild(el)}
else{el=document.createElement('canvas');el.setAttribute('aria-hidden','true');if(p.kind==='special')el.className='flw';else for(var k in p.data)el.dataset[k]=p.data[k];art.appendChild(el);s()}}
show(built);fetch('https://indusdictum.com/latest-essay.json').then(function(r){return r.ok&&r.json()}).then(function(e){if(e&&e.title&&/^https:\/\/indusdictum\.com\//.test(e.url)&&JSON.stringify(e)!==JSON.stringify(built))show(e)}).catch(function(){})})(document.querySelector('[data-essay]'),<?php echo wp_json_encode( dn_essay(), JSON_HEX_TAG | JSON_HEX_AMP ); ?>)</script>
	<?php
	return '<section class="wp-block-group id-sec">' . $head . ob_get_clean() . '</section>';
}, 10, 2 );

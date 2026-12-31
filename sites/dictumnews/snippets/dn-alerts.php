<?php
/**
 * DN App and Alerts - By Claude
 * Home Screen app, the "Alerts" button and its choices. Needs ID Readers 1.4 (which sends the alerts).
 * "Top news" alerts go only for stories ticked "Alert as Top news"; section alerts go for every new story there.
 */
defined( 'ABSPATH' ) || exit;

function dn_alert_sections() {
	return array( 'policy' => 'Policy', 'health' => 'Health', 'government' => 'Government', 'science' => 'Science', 'society' => 'Society', 'world' => 'World', 'economy' => 'Economy', 'defence' => 'Defence' );
}
add_filter( 'idr_alert_topics', function ( $topics, $p ) {
	$out = get_post_meta( $p->ID, 'id_top_alert', true ) ? array( 'section:top' ) : array();
	foreach ( get_the_category( $p->ID ) as $c ) {
		foreach ( array_merge( array( $c->term_id ), get_ancestors( $c->term_id, 'category' ) ) as $id ) {
			$out[] = 'section:' . get_term( $id )->slug;
		}
	}
	return array_values( array_unique( $out ) );
}, 10, 2 );
add_filter( 'idr_test_topics', function () {
	return array( 'section:top' );
} );
add_action( 'init', function () {
	register_post_meta( 'post', 'id_top_alert', array( 'type' => 'boolean', 'single' => true, 'show_in_rest' => true, 'auth_callback' => function () {
		return current_user_can( 'edit_posts' );
	} ) );
} );
add_action( 'add_meta_boxes_post', function () {
	add_meta_box( 'dn-alert', 'Alert', function ( $p ) {
		wp_nonce_field( 'dn-alert', 'dn_alert_nonce' );
		echo '<label><input type="checkbox" name="id_top_alert" value="1"' . checked( (bool) get_post_meta( $p->ID, 'id_top_alert', true ), true, false ) . '> Alert as Top news</label><p>Tick before pressing Publish.</p>';
	}, 'post', 'side', 'high', array( '__back_compat_meta_box' => false ) );
} );
add_action( 'save_post_post', function ( $id ) {
	if ( isset( $_POST['dn_alert_nonce'] ) && wp_verify_nonce( $_POST['dn_alert_nonce'], 'dn-alert' ) && current_user_can( 'edit_post', $id ) ) {
		update_post_meta( $id, 'id_top_alert', empty( $_POST['id_top_alert'] ) ? 0 : 1 );
	}
} );
function dn_alerts_show() {
	return function_exists( 'idr_alerts_on' ) && idr_alerts_on();
}
add_filter( 'render_block_id/masthead', function ( $html ) {
	return dn_alerts_show() ? str_replace( '<button type="button" class="id-btn" data-dark', '<button type="button" class="id-btn" data-dn-alerts aria-label="Alerts"><span class="dn-t">Alerts</span><span class="dn-i" aria-hidden="true">🔔</span></button><button type="button" class="id-btn" data-dark', $html ) : $html;
} );
add_action( 'wp_footer', function () {
	?>
<script>if(!/^wp\./.test(location.hostname)){[['manifest','/dictumnews.webmanifest'],['apple-touch-icon','/icons/apple-touch-icon.png']].forEach(function(l){var n=document.createElement('link');n.rel=l[0];n.href=l[1];document.head.appendChild(n)});if(navigator.serviceWorker)navigator.serviceWorker.register('/sw.js').catch(function(){})}</script>
	<?php
	if ( ! dn_alerts_show() ) {
		return;
	}
	?>
<style>.dn-i{display:none}@media(max-width:600px){.dn-t,.id-mast .id-r .id-btn .t{display:none}.dn-i,.id-mast .id-r .id-btn .i{display:inline}}.dn-al{border:0;padding:22px;width:min(360px,92vw);background:var(--wp--preset--color--base,#f4f1ea);color:var(--wp--preset--color--contrast,#161616);font:15px/1.4 system-ui}.dn-al::backdrop{background:#0008}.dn-al h2{margin:0 0 4px;font-size:24px}.dn-al label{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #8884}.dn-al input{width:20px;height:20px;accent-color:currentColor}.dn-al button{width:100%;margin-top:12px;padding:12px;font:inherit;cursor:pointer}.dn-al [hidden]{display:none}</style>
<dialog class="dn-al" aria-labelledby="dn-al-h"><form><h2 id="dn-al-h">News alerts</h2><p>Choose what to receive.</p>
<label><b>Top news</b><input type="checkbox" name="t" value="section:top" checked></label>
	<?php foreach ( dn_alert_sections() as $slug => $name ) { echo '<label>' . esc_html( $name ) . '<input type="checkbox" name="t" value="section:' . esc_attr( $slug ) . '"></label>'; } ?>
<button type="submit">Switch on alerts</button><button type="button" data-off hidden>Switch alerts off</button><button type="button" data-close>Close</button><p role="status"></p></form></dialog>
<script>(function(){var d=document.querySelector('.dn-al'),f=d.querySelector('form'),api='https://api.dictumnews.com',m,msg=function(t){d.querySelector('[role=status]').textContent=t},off=d.querySelector('[data-off]'),load=function(){return m?Promise.resolve(m):import('/alerts.js?v=1').then(function(x){return m=x})},get=function(){try{return JSON.parse(localStorage.dnAlerts||'null')}catch(e){return null}},paint=function(){var p=get();off.hidden=!p;f.querySelector('[type=submit]').textContent=p?'Save choices':'Switch on alerts';if(p)f.querySelectorAll('[name=t]').forEach(function(i){i.checked=p.indexOf(i.value)>-1})},fail=function(e){msg(e instanceof TypeError?'That didn’t work. Please try again.':e.message)},stop=function(){return load().then(function(x){return x.off(api)}).then(function(){localStorage.removeItem('dnAlerts');paint();msg('Alerts are off.')},fail)};
document.addEventListener('click',function(e){if(e.target.closest('[data-dn-alerts]')){msg('');paint();d.showModal();load().then(function(x){if(x.state()!=='ready')msg(x.words[x.state()])}).catch(function(){msg('Alerts work on dictumnews.com.')})}else if(e.target===d||e.target.closest('.dn-al [data-close]'))d.close()});
off.addEventListener('click',stop);
f.addEventListener('submit',function(e){e.preventDefault();var t=[].map.call(f.querySelectorAll('[name=t]:checked'),function(i){return i.value});if(!t.length)return void stop();if(!m)return void load().then(function(){msg('Press the button once more.')},fail);m.on(api,t).then(function(){localStorage.dnAlerts=JSON.stringify(t);paint();msg('Alerts are on.')},fail)})})()</script>
	<?php
} );

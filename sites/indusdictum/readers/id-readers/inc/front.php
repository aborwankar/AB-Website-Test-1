<?php
defined( 'ABSPATH' ) || exit;

// The comment area: what was published at the last build, replaced by the live thread when opened.
function idr_comments_html( $id ) {
	$all  = get_comments( array( 'post_id' => $id, 'status' => 'approve', 'type' => 'comment', 'order' => 'ASC' ) );
	$open = comments_open( $id );
	$list = '';
	foreach ( $all as $m ) {
		$list .= '<div class="id-cm' . ( $m->comment_parent ? ' re' : '' ) . '"><b>' . esc_html( $m->comment_author ) . '</b> <span class="id-meta">· ' . esc_html( mysql2date( 'j M Y', $m->comment_date ) ) . '</span>' . wpautop( esc_html( wp_strip_all_tags( $m->comment_content ) ) ) . '</div>';
	}
	if ( ! $all && ! $open ) {
		return '';
	}
	$privacy = get_privacy_policy_url();
	return '<details class="id-comments" id="comments" data-post="' . (int) $id . '"><summary>💬 Comments' . ( $all ? ' (' . count( $all ) . ')' : '' ) . '</summary>'
		. '<div class="idr-list">' . $list . '</div><div class="idr-form" hidden></div>'
		. '<template class="idr-privacy">Your name and comment are published; your email is not. We use it to verify you, moderate, and send reply alerts if you ask. To delete your comments, write to <a href="mailto:' . IDR_CONTACT . '">' . IDR_CONTACT . '</a>.'
		. ( $privacy ? ' <a href="' . esc_url( $privacy ) . '">Privacy policy</a>.' : '' ) . '</template>'
		. '<noscript><p class="id-meta">Turn on JavaScript to comment.</p></noscript></details>';
}
add_filter( 'render_block_id/comments', function ( $html, $block, $instance = null ) {
	$id = (int) ( $instance->context['postId'] ?? get_the_ID() );
	return $id && 'post' === get_post_type( $id ) && ! post_password_required( $id ) ? idr_comments_html( $id ) : $html;
}, 10, 3 );

function idr_form_html( $type ) {
	if ( 'newsletter' === $type ) {
		return '<form class="idr-f idr-news" data-type="newsletter"><h2>The newsletter</h2><label>Email <input type="email" name="email" required maxlength="100"></label><button class="id-btn solid">Sign up</button>'
			. '<p class="id-meta">We mail you a link to confirm. Every issue has an unsubscribe link.</p><p class="idr-msg" role="status"></p></form>';
	}
	$types = 'contact' === $type ? array( 'letter', 'tip', 'correction' ) : array( $type );
	$out   = '<form class="idr-f" data-type="' . esc_attr( $types[0] ) . '">';
	if ( count( $types ) > 1 ) {
		$out .= '<label>About <select name="type">';
		foreach ( $types as $t ) {
			$out .= '<option value="' . $t . '">' . esc_html( IDR_TYPES[ $t ] ) . '</option>';
		}
		$out .= '</select></label><p class="id-meta">A tip is not anonymous: our services see your network address, and anything you write here is stored.</p>';
	}
	return $out . '<label>Name <input name="name" maxlength="80" autocomplete="name"></label><label>Email <input type="email" name="email" maxlength="100" autocomplete="email"></label>'
		. '<label>Message <textarea name="message" rows="7" maxlength="5000" required></textarea></label>'
		. '<input name="botcheck" tabindex="-1" autocomplete="off" style="position:absolute;left:-9999px" aria-hidden="true">'
		. '<button class="id-btn solid">Send</button><p class="id-meta">Kept for 12 months, then deleted.</p><p class="idr-msg" role="status"></p></form>';
}
add_shortcode( 'id_form', function ( $a ) {
	$type = $a['type'] ?? 'contact';
	return 'newsletter' === $type || 'contact' === $type || isset( IDR_TYPES[ $type ] ) ? idr_form_html( $type ) : '';
} );
// the forms sit on these two pages without editing them
add_filter( 'the_content', function ( $content ) {
	if ( is_page() && in_the_loop() && is_main_query() && false === strpos( $content, 'idr-f' ) ) {
		if ( is_page( 'contact' ) ) {
			$content .= idr_form_html( 'contact' );
		} elseif ( is_page( 'write-for-us' ) ) {
			$content .= idr_form_html( 'writeforus' );
		}
	}
	return $content;
}, 20 );
add_filter( 'render_block_id/related', function ( $html ) {
	return is_singular( 'post' ) ? idr_form_html( 'newsletter' ) . $html : $html;
} );

// A loader of a few hundred bytes; the script itself comes only when a page needs it.
add_action( 'wp_footer', function () {
	$dir = wp_upload_dir();
	$cfg = array(
		'api'    => IDR_API,
		'box'    => hash( 'sha256', idr_key() ), // not secret: the service's var BOX
		'js'     => plugins_url( 'readers.js', dirname( __DIR__ ) . '/id-readers.php' ) . '?v=1.2',
		'titles' => wp_make_link_relative( $dir['baseurl'] ) . '/id-titles.json',
		'post'   => is_singular( 'post' ) ? get_queried_object_id() : 0,
	);
	echo '<script>(function(c){window.idr=c;var on;function go(){if(on)return;on=1;var s=document.createElement("script");s.src=c.js;document.body.appendChild(s)}'
		. 'var d=document.getElementById("comments");if(d){d.addEventListener("toggle",go);if(location.hash==="#comments")d.open=true}'
		. 'if(document.querySelector(".idr-f,.idr-poll")||/[?&]s=/.test(location.search))go();'
		. 'if(c.post&&Math.random()<.1&&navigator.sendBeacon)navigator.sendBeacon(c.api+"/hit",JSON.stringify({post:c.post}))})(' . wp_json_encode( $cfg ) . ')</script>' . "\n";
} );
add_action( 'wp_head', function () {
	echo '<style>.idr-f,.idr-box{display:grid;gap:10px;max-width:34em;margin:16px 0}.idr-f label,.idr-box label{display:grid;gap:4px;font-weight:600}.idr-f input,.idr-f textarea,.idr-f select,.idr-box input[type=text],.idr-box input[type=email],.idr-box textarea{font:inherit;padding:8px;border:1px solid currentColor;border-radius:2px;background:transparent;color:inherit;width:100%;box-sizing:border-box}.idr-box .idr-check{display:flex;gap:8px;font-weight:400;align-items:center}.idr-f button,.idr-box button[type=submit],.idr-box .idr-act{justify-self:start}.idr-box [hidden],.idr-box p:empty{display:none}.idr-act{background:none;border:0;padding:0;margin-right:14px;font:inherit;font-size:.85em;text-decoration:underline;color:inherit;cursor:pointer}.idr-msg:empty{display:none}.idr-news{border-top:1px solid;border-bottom:1px solid;padding:16px 0;max-width:none}.idr-poll{border-block:2px solid var(--id-ink);padding:14px 0 12px;margin:28px 0;font:16px/1.4 var(--id-ui)}.idr-poll h3{font:700 21px/1.18 var(--id-slab);margin:4px 0 12px}.idr-k{color:var(--id-pink);font-size:12px;font-weight:700;letter-spacing:.09em}.idr-a button,.idr-r{display:flex;width:100%;justify-content:space-between;gap:12px;text-align:left;border:1px solid var(--id-line);border-radius:2px;background:none;color:inherit;font:inherit;padding:10px 12px;margin:8px 0;box-sizing:border-box}.idr-a button{cursor:pointer}.idr-r{position:relative;overflow:hidden}.idr-r i{position:absolute;inset:0 auto 0 0;background:var(--id-tint)}.idr-r span{position:relative}.idr-r.me{border-color:var(--id-ink);font-weight:600}.idr-poll .idr-n{color:var(--id-mute);font-size:13px;margin:8px 0 0}</style>' . "\n";
} );

<?php
/**
 * Plugin Name: DN Ad Places - By Claude
 * Description: AdSense places on Home, section pages and articles, plus ads.txt. Off until switched on in Settings > DN Ad Places. Manual units only: no Auto ads, pop-ups, sticky or full-screen ads.
 * Version: 1.1
 */
defined( 'ABSPATH' ) || exit;

function dnads_opt( $k ) {
	$o = (array) get_option( 'dnads', array() );
	return $o[ $k ] ?? '';
}
function dnads_places() {
	return array(
		'home'    => 'Home, between the second and third sections',
		'home2'   => 'Home, lower down, above the footer',
		'section' => 'Section pages, after the sixth story',
		'art1'    => 'Article, after the fourth paragraph',
		'art2'    => 'Article, after the tenth paragraph (over 600 words)',
		'art3'    => 'Under the article',
	);
}
// ?dn_ads=preview draws the empty boxes, with no ad code, so places can be checked while ads are off.
function dnads_preview() {
	return isset( $_GET['dn_ads'] ) && 'preview' === $_GET['dn_ads']; // phpcs:ignore WordPress.Security.NonceVerification
}

function dnads_box( $place ) {
	static $css = false;
	$pub  = dnads_opt( 'pub' );
	$unit = dnads_opt( $place );
	$live = ! dnads_preview() && dnads_opt( 'on' ) && $pub && $unit;
	if ( ! $live && ! dnads_preview() ) {
		return '';
	}
	$out = '';
	if ( ! $css ) {
		$css = true;
		// Fixed height, so text doesn't jump when the advertisement arrives.
		$out = '<style>.dnads{margin:28px 0;text-align:center;clear:both;list-style:none}.dnads small{display:block;font:11px system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;opacity:.6;margin-bottom:4px}.dnads>div{height:250px;overflow:hidden}.id-rows>li.dnads{display:block}@media print{.dnads{display:none}}</style>';
	}
	if ( $live ) {
		$GLOBALS['dnads_units'] = ( $GLOBALS['dnads_units'] ?? 0 ) + 1;
		$inner = '<ins class="adsbygoogle" style="display:block;width:100%;height:250px" data-ad-client="' . esc_attr( $pub ) . '" data-ad-slot="' . esc_attr( $unit ) . '"></ins>';
	} else {
		$inner = '<div style="height:250px;border:1px dashed;opacity:.4"></div>';
	}
	$tag = 'section' === $place ? 'li' : 'aside';
	return $out . "<$tag class=\"dnads\" data-place=\"" . esc_attr( $place ) . '"><small>Advertisement</small><div>' . $inner . "</div></$tag>";
}

// The ad script goes at the end of the page, after the article text, and only if the page has a place.
add_action( 'wp_footer', function () {
	$n = $GLOBALS['dnads_units'] ?? 0;
	if ( $n ) {
		echo '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' . esc_attr( dnads_opt( 'pub' ) ) . '" crossorigin="anonymous"></script>';
		echo '<script>' . str_repeat( '(window.adsbygoogle=window.adsbygoogle||[]).push({});', (int) $n ) . '</script>' . "\n";
	}
}, 99 );

function dnads_allowed_article( $id ) {
	if ( post_password_required( $id ) || get_post_meta( $id, '_dnads_off', true ) || has_term( 'live-blog', 'article_type', $id ) ) {
		return false;
	}
	$author = (int) get_post_field( 'post_author', $id );
	// ProPublica bars using its stories mainly to earn ad income: never, whatever the settings say.
	if ( false !== stripos( (string) get_the_author_meta( 'user_nicename', $author ), 'propublica' ) ) {
		return false;
	}
	return ! in_array( $author, array_map( 'intval', (array) dnads_opt( 'off_users' ) ), true );
}
function dnads_words( $html ) {
	return count( preg_split( '/\s+/u', trim( wp_strip_all_tags( $html ) ), -1, PREG_SPLIT_NO_EMPTY ) );
}
/** Article places. Paragraphs inside quotes, tables, lists and figures are not counted or split. */
function dnads_in_article( $html ) {
	$words = dnads_words( $html );
	if ( $words < 150 ) {
		return $html;
	}
	preg_match_all( '~<(/?)(blockquote|table|figure|ul|ol|aside)\b|</p>~i', $html, $m, PREG_SET_ORDER | PREG_OFFSET_CAPTURE );
	$depth = 0;
	$ends  = array();
	foreach ( $m as $t ) {
		if ( ! isset( $t[2] ) ) {
			if ( 0 === $depth ) {
				$ends[] = $t[0][1] + 4;
			}
		} else {
			$depth = max( 0, $depth + ( '/' === $t[1][0] ? -1 : 1 ) );
		}
	}
	// Only with text still to come, so two places never sit together.
	$put = array();
	if ( count( $ends ) > 4 ) {
		$put[ $ends[3] ] = 'art1';
	}
	if ( $words > 600 && count( $ends ) > 10 ) {
		$put[ $ends[9] ] = 'art2';
	}
	$boxes = array();
	foreach ( $put as $at => $place ) {
		$boxes[ $at ] = dnads_box( $place ); // in reading order, so the style goes with the first
	}
	foreach ( array_reverse( $boxes, true ) as $at => $box ) {
		$html = substr_replace( $html, $box, $at, 0 );
	}
	return $html . dnads_box( 'art3' );
}

add_filter( 'render_block', function ( $html, $block ) {
	if ( is_admin() || wp_is_serving_rest_request() || is_feed() ) {
		return $html;
	}
	$name  = (string) $block['blockName'];
	$class = ' ' . ( $block['attrs']['className'] ?? '' ) . ' ';

	if ( 'core/post-content' === $name && is_singular( 'post' ) ) {
		return dnads_allowed_article( get_queried_object_id() ) ? dnads_in_article( $html ) : $html;
	}
	// Home: the category sections are the ones counted; the box goes above the third.
	if ( 'core/group' === $name && is_front_page() && ! is_paged() && false !== strpos( $class, ' id-sec ' ) && false === strpos( $class, ' id-c3 ' ) ) {
		foreach ( $block['innerBlocks'] as $b ) {
			if ( 'id/stories' === $b['blockName'] && 'category' === ( $b['attrs']['source'] ?? '' ) ) {
				static $sections = 0;
				return 3 === ++$sections ? dnads_box( 'home' ) . $html : $html;
			}
		}
	}
	// Home: the second box goes under the last block of columns, just above the footer.
	if ( 'core/group' === $name && is_front_page() && ! is_paged() && false !== strpos( $class, ' id-c3 ' ) && false !== strpos( $class, ' id-sec ' ) ) {
		return $html . dnads_box( 'home2' );
	}
	if ( 'core/post-template' === $name && is_category() && false !== strpos( $class, ' id-rows ' ) ) {
		$parts = preg_split( '~(?=<li class="wp-block-post )~', $html );
		if ( count( $parts ) > 7 ) { // opening tag, six stories and at least one more
			$parts[7] = dnads_box( 'section' ) . $parts[7];
			return implode( '', $parts );
		}
	}
	return $html;
}, 20, 2 );

// ads.txt
add_action( 'init', function () {
	$path = (string) wp_parse_url( $_SERVER['REQUEST_URI'] ?? '', PHP_URL_PATH ); // phpcs:ignore WordPress.Security.ValidatedSanitizedInput
	if ( '/ads.txt' === $path && dnads_opt( 'ads_txt' ) ) {
		status_header( 200 );
		header( 'Content-Type: text/plain; charset=utf-8' );
		echo dnads_opt( 'ads_txt' ) . "\n"; // phpcs:ignore WordPress.Security.EscapeOutput
		exit;
	}
} );

// Per article
add_action( 'add_meta_boxes_post', function () {
	add_meta_box( 'dnads', 'Advertisements', function ( $post ) {
		wp_nonce_field( 'dnads_post', 'dnads_nonce' );
		echo '<label><input type="checkbox" name="dnads_off" value="1" ' . checked( get_post_meta( $post->ID, '_dnads_off', true ), '1', false ) . '> No ads on this article</label>';
	}, null, 'side' );
} );
add_action( 'save_post_post', function ( $id ) {
	if ( ! isset( $_POST['dnads_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_POST['dnads_nonce'] ), 'dnads_post' ) || ! current_user_can( 'edit_post', $id ) ) {
		return;
	}
	if ( empty( $_POST['dnads_off'] ) ) {
		delete_post_meta( $id, '_dnads_off' );
	} else {
		update_post_meta( $id, '_dnads_off', '1' );
	}
} );

// Settings > DN Ad Places
function dnads_clean( $in ) {
	$in  = (array) $in;
	$pub = trim( (string) ( $in['pub'] ?? '' ) );
	if ( preg_match( '/^(ca-)?(pub-\d+)$/', $pub, $m ) ) {
		$pub = 'ca-' . $m[2];
	} elseif ( '' !== $pub ) {
		add_settings_error( 'dnads', 'pub', 'Publisher number not saved: it looks like pub-1234567890123456.' );
		$pub = dnads_opt( 'pub' );
	}
	$out = array(
		'on'        => empty( $in['on'] ) ? '' : '1',
		'pub'       => $pub,
		'ads_txt'   => trim( sanitize_textarea_field( $in['ads_txt'] ?? '' ) ),
		'off_users' => array_map( 'intval', (array) ( $in['off_users'] ?? array() ) ),
	);
	foreach ( array_keys( dnads_places() ) as $k ) {
		$out[ $k ] = preg_replace( '/\D/', '', (string) ( $in[ $k ] ?? '' ) );
	}
	return $out;
}
add_action( 'admin_init', function () {
	register_setting( 'dnads', 'dnads', array( 'sanitize_callback' => 'dnads_clean' ) );
} );
add_action( 'admin_menu', function () {
	add_options_page( 'DN Ad Places', 'DN Ad Places', 'manage_options', 'dnads', function () {
		$text = function ( $k, $label, $hint = '' ) {
			echo '<tr><th><label for="dnads-' . esc_attr( $k ) . '">' . esc_html( $label ) . '</label></th><td><input type="text" class="regular-text" id="dnads-' . esc_attr( $k ) . '" name="dnads[' . esc_attr( $k ) . ']" value="' . esc_attr( dnads_opt( $k ) ) . '" placeholder="' . esc_attr( $hint ) . '"></td></tr>';
		};
		echo '<div class="wrap"><h1>DN Ad Places</h1><form method="post" action="options.php">';
		settings_fields( 'dnads' );
		echo '<table class="form-table"><tr><th>Advertisements</th><td><label><input type="checkbox" name="dnads[on]" value="1" ' . checked( dnads_opt( 'on' ), '1', false ) . '> On for the whole site</label></td></tr>';
		$text( 'pub', 'AdSense publisher number', 'pub-…' );
		foreach ( dnads_places() as $k => $label ) {
			$text( $k, $label, 'ad unit number (empty = no ad here)' );
		}
		echo '<tr><th><label for="dnads-txt">ads.txt</label></th><td><textarea class="large-text code" rows="4" id="dnads-txt" name="dnads[ads_txt]">' . esc_textarea( dnads_opt( 'ads_txt' ) ) . '</textarea></td></tr><tr><th>No ads on articles by</th><td>';
		$off = array_map( 'intval', (array) dnads_opt( 'off_users' ) );
		foreach ( get_users( array( 'orderby' => 'display_name' ) ) as $u ) {
			$never = false !== stripos( $u->user_nicename, 'propublica' );
			echo '<label style="display:block"><input type="checkbox" name="dnads[off_users][]" value="' . (int) $u->ID . '" ' . checked( $never || in_array( (int) $u->ID, $off, true ), true, false ) . disabled( $never, true, false ) . '> ' . esc_html( $u->display_name ) . ( $never ? ' (always off)' : '' ) . '</label>';
		}
		echo '</td></tr></table>';
		submit_button();
		echo '<p><a href="' . esc_url( home_url( '/?dn_ads=preview' ) ) . '" target="_blank">See where the places are</a> (empty boxes; add ?dn_ads=preview to any section or article address).</p></form></div>';
	} );
} );

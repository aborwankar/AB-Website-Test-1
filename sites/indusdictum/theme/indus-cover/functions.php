<?php
/** Indus Dictum Cover - By Claude. Child theme: the parent's fields and blocks keep working. */
defined( 'ABSPATH' ) || exit;
foreach ( array( 'covers', 'fields', 'render' ) as $idc_part ) {
	require __DIR__ . "/inc/$idc_part.php";
}
add_filter( 'body_class', function ( $c ) {
	$c[] = 'idc';
	if ( idc_has_cover() ) {
		$c[] = 'idc-has-cover';
	}
	if ( is_singular( 'post' ) ) {
		$c[] = 'art';
	}
	return $c;
} );
/** A page that opens on a full cover, with the header lying on it. */
function idc_has_cover() {
	return ( is_front_page() && ! is_paged() ) || ( is_singular( 'post' ) && ! has_term( 'live-blog', 'article_type' ) );
}
add_action( 'wp_head', function () {
	echo '<link rel="preload" href="' . esc_url( get_theme_file_uri( 'assets/fonts/caslon.woff2' ) ) . '" as="font" type="font/woff2" crossorigin>' . "\n";
}, 2 );

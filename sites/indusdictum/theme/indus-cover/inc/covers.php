<?php
/** Cover colours and pictures. */
defined( 'ABSPATH' ) || exit;

/** colour => ground on the shelf, ground of a full cover, line and mark of a drawing, filter tables (r, g, b). */
function idc_dyes() {
	return array(
		'madder'   => array( '#2b070c', '#4d0a1c', '#f2b6c0', '#f3b95c', '0.149 0.639 0.984', '0.024 0.196 0.875', '0.059 0.310 0.886' ),
		'teal'     => array( '#06302d', '#0b3a36', '#a9d8d0', '#f3b95c', '0.016 0.122 0.851', '0.129 0.478 0.945', '0.122 0.447 0.902' ),
		'indigo'   => array( '#121c47', '#1a2a63', '#b9c6f2', '#f3b95c', '0.051 0.227 0.890', '0.078 0.341 0.914', '0.200 0.651 0.984' ),
		'turmeric' => array( '#3c1c05', '#4a2607', '#f0cf8e', '#fff1c9', '0.165 0.722 0.965', '0.071 0.412 0.824', '0.012 0.059 0.486' ),
		'plum'     => array( '#4a1233', '#4a1233', '#e3b4d2', '#f3b95c', '0.169 0.639 0.984', '0.043 0.227 0.875', '0.133 0.420 0.902' ),
		'slate'    => array( '#1b2023', '#262e33', '#c3cdd2', '#f3b95c', '0.063 0.373 0.933', '0.071 0.416 0.945', '0.078 0.439 0.941' ),
	);
}
/** The subjects the menu lists, with their cover colour. */
function idc_subjects() {
	return array(
		'politics' => 'madder', 'policy' => 'indigo', 'law' => 'slate', 'government' => 'indigo', 'economy' => 'turmeric',
		'business' => 'turmeric', 'tech' => 'slate', 'startups' => 'plum', 'science' => 'teal', 'environment' => 'teal',
		'health' => 'teal', 'society' => 'plum', 'culture' => 'plum',
	);
}
/** The subject category of an essay: its primary one if listed, else the first listed. */
function idc_subject( $id ) {
	$known = idc_subjects();
	$cats  = (array) get_the_category( $id );
	$first = id_primary_category( $id );
	foreach ( array_merge( $first ? array( $first ) : array(), $cats ) as $c ) {
		if ( isset( $known[ $c->slug ] ) ) {
			return $c;
		}
	}
	return $first;
}
function idc_dye( $id ) {
	$d = get_post_meta( $id, 'id_dye', true );
	if ( isset( idc_dyes()[ $d ] ) ) {
		return $d;
	}
	$c = idc_subject( $id );
	return $c ? ( idc_subjects()[ $c->slug ] ?? 'madder' ) : 'madder';
}
/** 'photo', 'drawn' or 'special' (a small script in assets/draw named after the essay's address). */
function idc_art( $id ) {
	$a = get_post_meta( $id, 'id_art', true );
	if ( 'special' === $a && file_exists( get_stylesheet_directory() . '/assets/draw/' . get_post_field( 'post_name', $id ) . '.js' ) ) {
		return 'special';
	}
	return ( 'drawn' === $a || 'special' === $a || ! has_post_thumbnail( $id ) ) ? 'drawn' : 'photo';
}
function idc_script( $handle, $file ) {
	wp_enqueue_script( $handle, get_theme_file_uri( "assets/$file" ), array(), wp_get_theme()->get( 'Version' ), array( 'strategy' => 'defer', 'in_footer' => true ) );
}
/** The SVG filters this page uses are printed once, at the end. */
function idc_use_dye( $d = '' ) {
	static $used = array();
	if ( $d ) {
		$used[ $d ] = true;
	}
	return array_keys( $used );
}
add_action( 'wp_footer', function () {
	$all = idc_dyes();
	$out = '';
	foreach ( idc_use_dye() as $d ) {
		$out .= '<filter id="dye-' . $d . '" color-interpolation-filters="sRGB"><feColorMatrix values=".245 .822 .083 0 -.075 .245 .822 .083 0 -.075 .245 .822 .083 0 -.075 0 0 0 1 0"/><feComponentTransfer>'
			. '<feFuncR type="table" tableValues="' . $all[ $d ][4] . '"/><feFuncG type="table" tableValues="' . $all[ $d ][5] . '"/><feFuncB type="table" tableValues="' . $all[ $d ][6] . '"/></feComponentTransfer></filter>';
	}
	if ( $out ) {
		echo '<svg width="0" height="0" aria-hidden="true" style="position:absolute">' . $out . '</svg>' . "\n";
	}
}, 5 );
function idc_canvas( $id, $ground, $class = 'draw' ) {
	idc_script( 'idc-covers', 'covers.js' );
	$d = idc_dyes()[ idc_dye( $id ) ];
	$c = idc_subject( $id );
	// an essay with a special cover keeps flowers on its small cover too
	$kind = 'special' === idc_art( $id ) ? 'Culture' : ( $c ? $c->name : '' );
	return '<canvas class="' . $class . '" data-title="' . esc_attr( idc_plain_title( $id ) ) . '" data-subject="' . esc_attr( $kind )
		. '" data-ground="' . $ground . '" data-line="' . $d[2] . '" data-mark="' . $d[3] . '" aria-hidden="true"></canvas>';
}
function idc_plain_title( $id ) {
	return html_entity_decode( wp_strip_all_tags( get_the_title( $id ) ), ENT_QUOTES, 'UTF-8' );
}
/** The dyed photograph. */
function idc_photo( $id, $size, $sizes, $first = false ) {
	$d = idc_dye( $id );
	idc_use_dye( $d );
	$attr = array( 'sizes' => $sizes, 'style' => "filter:url(#dye-$d)", 'class' => 'plate' );
	$attr[ $first ? 'fetchpriority' : 'loading' ] = $first ? 'high' : 'lazy';
	if ( $first ) {
		$attr['loading'] = false;
	}
	return get_the_post_thumbnail( $id, $size, $attr );
}

// A drawn cover cannot be drawn by a sharing service, and its essay's photo may be one we no longer show: use one general picture.
foreach ( array( 'facebook', 'twitter' ) as $idc_net ) {
	add_filter( "rank_math/opengraph/$idc_net/image", function ( $url ) {
		$id = is_singular( 'post' ) ? get_queried_object_id() : 0;
		return $id && in_array( get_post_meta( $id, 'id_art', true ), array( 'drawn', 'special' ), true ) ? get_theme_file_uri( 'assets/img/share.png' ) : $url;
	} );
}

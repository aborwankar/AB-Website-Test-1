<?php
defined( 'ABSPATH' ) || exit;

/** The staff account: its articles count as News unless a type is ticked. */
function id_staff_id() {
	static $id = null;
	if ( null === $id ) {
		$u  = get_user_by( 'login', 'indusdictumstaff' );
		$id = $u ? (int) $u->ID : 0;
	}
	return $id;
}
/** Article label: the ticked type, else Cartoon / News / Opinion by rule. No database writes. */
function id_label( $post_id ) {
	$t = get_the_terms( $post_id, 'article_type' );
	if ( $t && ! is_wp_error( $t ) ) {
		return $t[0]->name;
	}
	if ( has_category( 'comic-strip', $post_id ) ) {
		return 'Cartoon';
	}
	return (int) get_post_field( 'post_author', $post_id ) === id_staff_id() ? 'News' : 'Opinion';
}
function id_primary_category( $post_id ) {
	$cats = get_the_category( $post_id );
	if ( ! $cats ) {
		return null;
	}
	$want = (int) get_post_meta( $post_id, 'rank_math_primary_category', true );
	foreach ( $cats as $c ) {
		if ( $c->term_id === $want ) {
			return $c;
		}
	}
	foreach ( $cats as $c ) {
		if ( $c->parent ) {
			return $c;
		}
	}
	return $cats[0];
}
function id_date( $post_id, $format = 'j M Y' ) {
	return get_the_date( $format, $post_id );
}
/** Featured picture at one of the site's three sizes, with srcset. */
function id_picture( $post_id, $size = 'id-480', $sizes = '(min-width:900px) 380px, 100vw', $first = false ) {
	if ( ! has_post_thumbnail( $post_id ) ) {
		return '';
	}
	$attr = array( 'sizes' => $sizes );
	if ( $first ) {
		$attr['loading']       = false;
		$attr['fetchpriority'] = 'high';
	} else {
		$attr['loading'] = 'lazy';
	}
	return get_the_post_thumbnail( $post_id, $size, $attr );
}
function id_writer_picture( $user_id, $class = 'id-face' ) {
	$url  = get_user_meta( $user_id, 'id_picture', true );
	$name = get_the_author_meta( 'display_name', $user_id );
	if ( $url ) {
		return '<img class="' . esc_attr( $class ) . '" src="' . esc_url( $url ) . '" alt="" width="84" height="84" loading="lazy">';
	}
	return '<span class="' . esc_attr( $class ) . '" aria-hidden="true">' . esc_html( mb_strtoupper( mb_substr( $name, 0, 1 ) ) ) . '</span>';
}

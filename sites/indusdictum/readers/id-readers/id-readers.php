<?php
/**
 * Plugin Name: ID Readers - By Claude
 * Description: Comments, reader forms, newsletter box, search and most read for Indus Dictum. WordPress collects from the indus-readers service on Cloudflare and publishes approved comments back to it.
 * Version: 1.0
 */
defined( 'ABSPATH' ) || exit;

defined( 'IDR_API' ) || define( 'IDR_API', 'https://api.indusdictum.com' );
const IDR_CONTACT = 'contact@indusdictum.com';

// The key is made by WordPress itself and never shown. The service knows only its fingerprint.
function idr_key() {
	if ( ! get_option( 'idr_key' ) ) {
		add_option( 'idr_key', bin2hex( random_bytes( 32 ) ), '', false );
	}
	return (string) get_option( 'idr_key' );
}
function idr_call( $path, $body = array() ) {
	$r = wp_remote_post( IDR_API . $path, array(
		'timeout' => 20,
		'headers' => array( 'X-Readers-Key' => idr_key(), 'Content-Type' => 'application/json' ),
		'body'    => wp_json_encode( $body ? $body : new stdClass() ),
	) );
	$ok  = ! is_wp_error( $r ) && 200 === wp_remote_retrieve_response_code( $r );
	$out = $ok ? json_decode( wp_remote_retrieve_body( $r ), true ) : null;
	update_option( 'idr_last', array( 'at' => time(), 'ok' => $ok, 'error' => $ok ? '' : ( is_wp_error( $r ) ? $r->get_error_message() : 'HTTP ' . wp_remote_retrieve_response_code( $r ) ) ), false );
	return is_array( $out ) ? $out : null;
}

require __DIR__ . '/inc/sync.php';
require __DIR__ . '/inc/admin.php';
require __DIR__ . '/inc/front.php';

register_activation_hook( __FILE__, function () {
	global $wpdb;
	idr_key();
	update_option( 'default_comment_status', 'open' );
	// send the comments that are already published, and every article for search
	$posts = $wpdb->get_col( "SELECT DISTINCT comment_post_ID FROM $wpdb->comments WHERE comment_approved = '1' AND comment_type = 'comment'" );
	update_option( 'idr_threads', array_map( 'intval', $posts ), false );
	update_option( 'idr_index_from', 0, false );
} );
register_deactivation_hook( __FILE__, function () {
	wp_clear_scheduled_hook( 'idr_tick' );
} );

<?php
/**
 * Plugin Name: AB first-run setup - By Claude
 * Description: Runs once after installation: theme, plugins, permalinks, hidden from search engines.
 */
add_action( 'admin_init', function () {
	if ( get_option( 'ab_first_run_done' ) || ! current_user_can( 'activate_plugins' ) ) {
		return;
	}
	update_option( 'ab_first_run_done', 1 );
	update_option( 'blog_public', 0 );
	switch_theme( 'hello-elementor' );
	require_once ABSPATH . 'wp-admin/includes/plugin.php';
	foreach ( array_keys( get_plugins() ) as $plugin ) {
		activate_plugin( $plugin );
	}
	global $wp_rewrite;
	$wp_rewrite->set_permalink_structure( '/post/%postname%/' );
	flush_rewrite_rules( false );
} );

<?php
/**
 * Plugin Name: AB first-run setup - By Claude
 * Description: Runs once after installation: theme, plugins, permalinks and search engine setting.
 */
add_action( 'admin_init', function () {
	if ( get_option( 'ab_first_run_done' ) || ! current_user_can( 'activate_plugins' ) ) {
		return;
	}
	update_option( 'ab_first_run_done', 1 );
	// setup.py writes the chosen profile and theme into these two lines
	$profile = 'standard';
	$theme   = 'hello-elementor';
	$news    = 'news' === $profile;
	// news: the public copy is made from these pages, so search engines must not be discouraged
	// (.htaccess already keeps this editing address out of them)
	update_option( 'blog_public', $news ? 1 : 0 );
	if ( $news ) {
		update_option( 'uploads_use_yearmonth_folders', 1 );
		update_option( 'timezone_string', 'Asia/Kolkata' );
	}
	switch_theme( $theme );
	require_once ABSPATH . 'wp-admin/includes/plugin.php';
	foreach ( array_keys( get_plugins() ) as $plugin ) {
		activate_plugin( $plugin );
	}
	global $wp_rewrite;
	$wp_rewrite->set_permalink_structure( $news ? '/%year%/%monthnum%/%day%/%postname%/' : '/post/%postname%/' );
	flush_rewrite_rules( false );
} );

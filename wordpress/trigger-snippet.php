<?php
/**
 * WPCode title: Static site deploy trigger - By Claude
 *
 * WordPress -> GitHub Actions -> Cloudflare Pages (ankurborwankar.com)
 *
 * Add as a PHP snippet in WPCode (run everywhere). It asks GitHub to
 * re-export and redeploy the static site whenever public content is
 * published, updated or unpublished, including WPCode snippet saves.
 * Saves within two minutes of each other are grouped into one export.
 * Just before asking for an export it clears the Elementor CSS cache, the
 * WP-Optimize page cache and the Rank Math sitemap cache (when those plugins
 * are present), so the crawler never copies stale or missing CSS, or a
 * sitemap that still lists noindexed pages.
 *
 * Needs, in wp-config.php (above "That's all, stop editing!"):
 *   define( 'AB_STATIC_GH_TOKEN', 'github_pat_...' );
 */

if ( ! defined( 'AB_STATIC_GH_REPO' ) ) {
	define( 'AB_STATIC_GH_REPO', 'aborwankar/AB-Website-Test-1' );
}

add_action( 'transition_post_status', function ( $new_status, $old_status, $post ) {
	if ( wp_is_post_revision( $post ) || wp_is_post_autosave( $post ) ) {
		return;
	}
	if ( 'publish' !== $new_status && 'publish' !== $old_status ) {
		return; // drafts and private changes don't affect the public site
	}
	$type   = get_post_type_object( $post->post_type );
	$always = array( 'foogallery', 'elementor_library', 'elementor-hf', 'nav_menu_item', 'wpcode' );
	if ( ! $type || ( ! $type->public && ! in_array( $post->post_type, $always, true ) ) ) {
		return;
	}
	update_option( 'ab_static_last_queue', gmdate( 'c' ) . ' ' . $post->post_type, false );
	ab_static_queue_deploy();
}, 10, 3 );

// Menus, site title/logo and Customizer changes
add_action( 'wp_update_nav_menu', 'ab_static_queue_deploy' );
add_action( 'customize_save_after', 'ab_static_queue_deploy' );

function ab_static_queue_deploy() {
	if ( ! wp_next_scheduled( 'ab_static_deploy' ) ) {
		wp_schedule_single_event( time() + 120, 'ab_static_deploy' );
	}
}

add_action( 'ab_static_deploy', function () {
	if ( ! defined( 'AB_STATIC_GH_TOKEN' ) ) {
		update_option( 'ab_static_last_deploy', gmdate( 'c' ) . ' token missing', false );
		return;
	}
	// Fresh caches first (lesson from ankurborwankar.com: stale cache = missing CSS)
	if ( class_exists( '\Elementor\Plugin' ) && isset( \Elementor\Plugin::$instance->files_manager ) ) {
		\Elementor\Plugin::$instance->files_manager->clear_cache();
	}
	if ( function_exists( 'wpo_cache_flush' ) ) {
		wpo_cache_flush();
	}
	if ( class_exists( '\RankMath\Sitemap\Cache' ) ) {
		\RankMath\Sitemap\Cache::invalidate_storage();
	}
	update_option( 'ab_static_last_deploy', gmdate( 'c' ) . ' started', false );
	$response = wp_remote_post(
		'https://api.github.com/repos/' . AB_STATIC_GH_REPO . '/dispatches',
		array(
			'timeout' => 15,
			'headers' => array(
				'Accept'               => 'application/vnd.github+json',
				'Authorization'        => 'Bearer ' . AB_STATIC_GH_TOKEN,
				'X-GitHub-Api-Version' => '2022-11-28',
				'User-Agent'           => 'WordPress-Static-Export',
			),
			'body'    => wp_json_encode(
				array(
					'event_type'     => 'wordpress_publish',
					'client_payload' => array( 'site' => 'ankurborwankar' ),
				)
			),
		)
	);
	$result = is_wp_error( $response ) ? $response->get_error_message() : 'HTTP ' . wp_remote_retrieve_response_code( $response );
	update_option( 'ab_static_last_deploy', gmdate( 'c' ) . ' ' . $result, false );
} );

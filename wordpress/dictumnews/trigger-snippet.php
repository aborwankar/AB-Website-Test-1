<?php
/**
 * WPCode title: DN Static site deploy trigger - By Claude
 *
 * dictumnews.com: WordPress -> GitHub Actions -> Cloudflare Pages. PHP snippet, "Run Everywhere".
 * A published, updated or unpublished article asks for an export two minutes later. A change that is
 * not an article (page, menu, block, template, snippet, writer's profile) asks for a full read, because
 * it does not change any article's date. Comments never start a build.
 * Needs AB_STATIC_GH_TOKEN in wp-config.php (migrate.yml, phase wp-token).
 */

add_action( 'transition_post_status', function ( $new, $old, $post ) {
	if ( wp_is_post_revision( $post ) || wp_is_post_autosave( $post ) || ( 'publish' !== $new && 'publish' !== $old ) ) {
		return;
	}
	$type   = get_post_type_object( $post->post_type );
	$shared = array( 'wp_block', 'wp_template', 'wp_template_part', 'wp_navigation', 'wp_global_styles', 'nav_menu_item', 'wpcode' );
	if ( in_array( $post->post_type, $shared, true ) ) {
		dnst_static_queue( true );
	} elseif ( $type && $type->public ) {
		dnst_static_queue( 'post' !== $post->post_type );
	}
}, 10, 3 );

foreach ( array( 'wp_update_nav_menu', 'customize_save_after', 'switch_theme', 'profile_update', 'edited_term' ) as $hook ) {
	add_action( $hook, function () {
		dnst_static_queue( true );
	} );
}

function dnst_static_queue( $full = false ) {
	if ( $full ) {
		// kept for an hour: a later article save must not replace a waiting full read
		set_transient( 'dnst_static_full', 1, HOUR_IN_SECONDS );
	}
	if ( ! wp_next_scheduled( 'dnst_static_deploy' ) ) {
		wp_schedule_single_event( time() + 120, 'dnst_static_deploy' );
	}
}

add_action( 'dnst_static_deploy', function () {
	if ( ! defined( 'AB_STATIC_GH_TOKEN' ) ) {
		return;
	}
	// a fresh sitemap, so the export sees every article
	if ( class_exists( '\RankMath\Sitemap\Cache' ) ) {
		\RankMath\Sitemap\Cache::invalidate_storage();
	}
	$payload = array( 'site' => 'dictumnews' );
	if ( get_transient( 'dnst_static_full' ) ) {
		$payload['full'] = 'yes';
	}
	wp_remote_post(
		'https://api.github.com/repos/aborwankar/AB-Website-Test-1/dispatches',
		array(
			'timeout' => 15,
			'headers' => array(
				'Accept'               => 'application/vnd.github+json',
				'Authorization'        => 'Bearer ' . AB_STATIC_GH_TOKEN,
				'X-GitHub-Api-Version' => '2022-11-28',
				'User-Agent'           => 'WordPress-Static-Export',
			),
			'body'    => wp_json_encode( array( 'event_type' => 'wordpress_publish', 'client_payload' => $payload ) ),
		)
	);
} );

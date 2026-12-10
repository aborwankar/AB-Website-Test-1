<?php
/**
 * WordPress -> GitHub Actions -> Cloudflare Pages
 *
 * Add as a PHP snippet in WPCode (run everywhere). It asks GitHub to
 * re-export and redeploy the static site whenever public content is
 * published, updated or unpublished. Saves within two minutes of each
 * other are grouped into one export.
 *
 * Needs, in wp-config.php (above "That's all, stop editing!"):
 *   define( 'AB_STATIC_GH_REPO',  'YOUR-GITHUB-USERNAME/YOUR-REPO' );
 *   define( 'AB_STATIC_GH_TOKEN', 'github_pat_...' );
 */

add_action( 'transition_post_status', function ( $new_status, $old_status, $post ) {
	if ( wp_is_post_revision( $post ) || wp_is_post_autosave( $post ) ) {
		return;
	}
	if ( 'publish' !== $new_status && 'publish' !== $old_status ) {
		return; // drafts and private changes don't affect the public site
	}
	$type = get_post_type_object( $post->post_type );
	$always = array( 'foogallery', 'elementor_library', 'elementor-hf', 'nav_menu_item' );
	if ( ! $type || ( ! $type->public && ! in_array( $post->post_type, $always, true ) ) ) {
		return;
	}
	ab_static_queue_deploy();
}, 10, 3 );

// Menus and site title/logo changes
add_action( 'wp_update_nav_menu', 'ab_static_queue_deploy' );
add_action( 'customize_save_after', 'ab_static_queue_deploy' );

function ab_static_queue_deploy() {
	if ( ! wp_next_scheduled( 'ab_static_deploy' ) ) {
		wp_schedule_single_event( time() + 120, 'ab_static_deploy' );
	}
}

add_action( 'ab_static_deploy', function () {
	if ( ! defined( 'AB_STATIC_GH_REPO' ) || ! defined( 'AB_STATIC_GH_TOKEN' ) ) {
		return;
	}
	wp_remote_post(
		'https://api.github.com/repos/' . AB_STATIC_GH_REPO . '/dispatches',
		array(
			'timeout' => 15,
			'headers' => array(
				'Accept'               => 'application/vnd.github+json',
				'Authorization'        => 'Bearer ' . AB_STATIC_GH_TOKEN,
				'X-GitHub-Api-Version' => '2022-11-28',
				'User-Agent'           => 'WordPress-Static-Export',
			),
			'body'    => wp_json_encode( array( 'event_type' => 'wordpress_publish' ) ),
		)
	);
} );

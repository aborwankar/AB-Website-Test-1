<?php
/**
 * WPCode title: Static site deploy trigger - Borwankar Law - By Claude
 *
 * borwankarlaw.com: WordPress -> GitHub Actions -> Cloudflare Pages
 *
 * WPCode: Add Snippet > PHP Snippet, "Run Everywhere", Active. Same as the
 * dictummedia.com snippet, but tells the workflow which site to export
 * (client_payload.site = borwankarlaw). Clears the Elementor CSS cache, the
 * WP-Optimize page cache and the Rank Math sitemap cache just before asking
 * for an export, so the crawler never copies stale or missing CSS, or a
 * sitemap that still lists noindexed pages. (Assumes Borwankar Law runs the
 * same plugin stack as the other two sites; remove the lines for plugins it
 * doesn't use.)
 * Saves within two minutes of each other are grouped into one export.
 *
 * Needs, in wp-config.php (above "That's all, stop editing!"), pasted by you:
 *   define( 'AB_STATIC_GH_REPO',  'aborwankar/AB-Website-Test-1' );
 *   define( 'AB_STATIC_GH_TOKEN', 'github_pat_...' );
 * (Same constants as the other sites - one token covers all triggers.)
 */

add_action( 'transition_post_status', function ( $new_status, $old_status, $post ) {
        if ( wp_is_post_revision( $post ) || wp_is_post_autosave( $post ) ) {
                return;
        }
        if ( 'publish' !== $new_status && 'publish' !== $old_status ) {
                return; // drafts and private changes don't affect the public site
        }
        $type   = get_post_type_object( $post->post_type );
        $always = array( 'elementor_library', 'elementor-hf', 'nav_menu_item', 'wpcode' );
        if ( ! $type || ( ! $type->public && ! in_array( $post->post_type, $always, true ) ) ) {
                return;
        }
        bl_static_queue_deploy();
}, 10, 3 );

// Menus, site title/logo and Customizer changes
add_action( 'wp_update_nav_menu', 'bl_static_queue_deploy' );
add_action( 'customize_save_after', 'bl_static_queue_deploy' );

function bl_static_queue_deploy() {
        if ( ! wp_next_scheduled( 'bl_static_deploy' ) ) {
                wp_schedule_single_event( time() + 120, 'bl_static_deploy' );
        }
}

add_action( 'bl_static_deploy', function () {
        if ( ! defined( 'AB_STATIC_GH_REPO' ) || ! defined( 'AB_STATIC_GH_TOKEN' ) ) {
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
                        'body'    => wp_json_encode(
                                array(
                                        'event_type'     => 'wordpress_publish',
                                        'client_payload' => array( 'site' => 'borwankarlaw' ),
                                )
                        ),
                )
        );
} );

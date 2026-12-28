<?php
/** Weight: no emoji or embed scripts, three picture sizes, embeds become light links. */
defined( 'ABSPATH' ) || exit;

add_action( 'init', function () {
	remove_action( 'wp_head', 'print_emoji_detection_script', 7 );
	remove_action( 'wp_print_styles', 'print_emoji_styles' );
	remove_action( 'wp_enqueue_scripts', 'wp_enqueue_emoji_styles' );
	remove_action( 'wp_head', 'wp_oembed_add_discovery_links' );
	remove_action( 'wp_head', 'wp_oembed_add_host_js' );
	remove_action( 'wp_head', 'wp_generator' );
	remove_filter( 'the_content', array( $GLOBALS['wp_embed'], 'autoembed' ), 8 );
	// no feed for a single article's comments
	remove_action( 'wp_head', 'feed_links_extra', 3 );
	add_action( 'wp_head', function () {
		if ( ! is_singular() ) {
			feed_links_extra();
		}
	}, 3 );
} );
add_filter( 'emoji_svg_url', '__return_false' );
add_action( 'wp_enqueue_scripts', function () {
	wp_dequeue_script( 'comment-reply' );
	wp_dequeue_style( 'classic-theme-styles' );
}, 100 );
// Gravatar would send every reader to an outside server.
add_filter( 'pre_option_show_avatars', '__return_zero' );

add_filter( 'max_srcset_image_width', function () {
	return 1600;
} );
add_filter( 'image_size_names_choose', function () {
	return array( 'id-480' => 'Small (480)', 'id-960' => 'Normal (960)', 'id-1600' => 'Wide (1600)', 'full' => 'Original' );
} );
// Pictures inside old articles point at the original file; serve the 960 copy, with the others in srcset.
add_filter( 'wp_content_img_tag', function ( $tag, $context, $attachment_id ) {
	if ( $attachment_id ) {
		$src = wp_get_attachment_image_src( $attachment_id, 'id-960' );
		if ( $src && $src[3] ) {
			$tag = preg_replace( '/(\ssrc=")[^"]*(")/', '${1}' . esc_url( $src[0] ) . '${2}', $tag, 1 );
		}
	}
	return $tag;
}, 20, 3 );

/** A link card instead of an outside script or player. YouTube loads only when pressed. */
function id_embed_card( $url ) {
	$host = preg_replace( '/^www\./', '', (string) wp_parse_url( $url, PHP_URL_HOST ) );
	if ( preg_match( '~(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))([\w-]{11})~', $url, $m ) ) {
		return '<p class="id-embed"><a href="' . esc_url( $url ) . '" data-yt="' . esc_attr( $m[1] ) . '">▶ Play the video (YouTube)</a></p>';
	}
	$names = array( 'twitter.com' => 'X (Twitter)', 'x.com' => 'X (Twitter)', 'facebook.com' => 'Facebook', 'instagram.com' => 'Instagram', 'vimeo.com' => 'Vimeo' );
	return '<p class="id-embed"><a href="' . esc_url( $url ) . '" rel="noopener">View this on ' . esc_html( $names[ $host ] ?? $host ) . ' ›</a></p>';
}
add_filter( 'render_block', function ( $html, $block ) {
	$name = (string) $block['blockName'];
	if ( 'core/embed' === $name || 0 === strpos( $name, 'core-embed/' ) ) {
		$url = $block['attrs']['url'] ?? '';
		return $url ? id_embed_card( $url ) : $html;
	}
	// The old "Follow ID" box repeats on 1,400 articles and its sign-up form is dead.
	if ( 'core/block' === $name && ! empty( $block['attrs']['ref'] ) && 'Follow ID Block' === get_the_title( (int) $block['attrs']['ref'] ) ) {
		return '';
	}
	return $html;
}, 10, 2 );
add_filter( 'the_content', function ( $c ) {
	return preg_replace( '~<script\b[^>]*(?:platform\.twitter\.com|instagram\.com|connect\.facebook\.net)[^>]*>\s*</script>~i', '', $c );
}, 20 );

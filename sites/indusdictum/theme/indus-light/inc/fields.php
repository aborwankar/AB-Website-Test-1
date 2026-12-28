<?php
/** Article type, series, the article fields, writer picture and the breaking bar. */
defined( 'ABSPATH' ) || exit;

add_action( 'init', function () {
	register_taxonomy( 'article_type', 'post', array(
		'labels'             => array( 'name' => 'Article type', 'singular_name' => 'Article type' ),
		'hierarchical'       => true, // tick boxes in the editor
		'public'             => false,
		'show_ui'            => true,
		'show_in_rest'       => true,
		'show_admin_column'  => true,
		'rewrite'            => false,
	) );
	register_taxonomy( 'series', 'post', array(
		'labels'            => array( 'name' => 'Series', 'singular_name' => 'Series', 'add_new_item' => 'Add new series' ),
		'public'            => true,
		'show_in_rest'      => true,
		'show_admin_column' => true,
		'rewrite'           => array( 'slug' => 'series', 'with_front' => false ),
	) );
} );
add_action( 'after_switch_theme', function () {
	foreach ( array( 'News', 'Opinion', 'Editorial', 'Analysis', 'Interview', 'Cartoon', 'Live blog' ) as $name ) {
		if ( ! term_exists( $name, 'article_type' ) ) {
			wp_insert_term( $name, 'article_type' );
		}
	}
	id_first_setup();
	flush_rewrite_rules();
} );

/** Run once, on first activation: the pages the menus link to, two drafts to copy, list length and schema type. */
function id_first_setup() {
	if ( get_option( 'id_setup_done' ) ) {
		return;
	}
	foreach ( array( 'opinion' => array( 'Opinion', 'page-opinion' ), 'live' => array( 'Live', 'page-live' ), 'saved' => array( 'Saved articles', 'page-saved' ), 'archive' => array( 'Archive by month', 'page-archive' ) ) as $slug => $p ) {
		if ( ! get_page_by_path( $slug ) ) {
			wp_insert_post( array( 'post_type' => 'page', 'post_status' => 'publish', 'post_name' => $slug, 'post_title' => $p[0], 'page_template' => $p[1], 'comment_status' => 'closed' ) );
		}
	}
	$para = function ( $t ) {
		return "<!-- wp:paragraph -->\n<p>$t</p>\n<!-- /wp:paragraph -->";
	};
	$head = "<!-- wp:heading -->\n<h2 class=\"wp-block-heading\">Sub-heading</h2>\n<!-- /wp:heading -->";
	wp_insert_post( array(
		'post_status'  => 'draft',
		'post_title'   => 'TEMPLATE, do not publish: Indus Dictum article',
		'post_excerpt' => 'One-line summary of the story.',
		'post_content' => $para( 'Opening paragraph.' ) . "\n\n" . $head . "\n\n" . $para( 'Body text.' ),
	) );
	$live = wp_insert_post( array(
		'post_status'  => 'draft',
		'post_title'   => 'TEMPLATE, do not publish: Indus Dictum live blog',
		'post_excerpt' => 'What this live coverage is about.',
		'post_content' => "<!-- wp:id/entry {\"time\":\"2027-01-01T10:00\"} -->\n<!-- wp:heading {\"level\":3} -->\n<h3 class=\"wp-block-heading\">Entry headline</h3>\n<!-- /wp:heading -->\n\n" . $para( 'What happened.' ) . "\n<!-- /wp:id/entry -->",
	) );
	if ( $live ) {
		wp_set_object_terms( $live, 'Live blog', 'article_type' );
	}
	update_option( 'posts_per_page', 20 );
	$rm = get_option( 'rank-math-options-titles' );
	if ( is_array( $rm ) ) {
		$rm['pt_post_default_rich_snippet'] = 'article';
		$rm['pt_post_default_article_type'] = 'NewsArticle';
		update_option( 'rank-math-options-titles', $rm );
	}
	update_option( 'id_setup_done', 1 );
}

function id_fields() {
	return array(
		'id_lead'       => array( 'Lead story on the front page', 'check' ),
		'id_pick'       => array( 'Front-page pick: position 1, 2 or 3 (empty = not a pick)', 'number' ),
		'id_keypoints'  => array( 'Key points (one per line)', 'area' ),
		'id_caption'    => array( 'Lead picture caption', 'text' ),
		'id_credit'     => array( 'Picture credit', 'text' ),
		'id_correction' => array( 'Correction or clarification (shown under the article)', 'area' ),
	);
}
add_action( 'add_meta_boxes_post', function () {
	add_meta_box( 'id_fields', 'Indus Dictum', function ( $post ) {
		wp_nonce_field( 'id_fields', 'id_fields_nonce' );
		echo '<p>The one-line summary is the <b>Excerpt</b> box in the sidebar.</p>';
		foreach ( id_fields() as $k => $f ) {
			$v = get_post_meta( $post->ID, $k, true );
			echo '<p><label style="display:block;font-weight:600" for="' . esc_attr( $k ) . '">' . esc_html( $f[0] ) . '</label>';
			if ( 'check' === $f[1] ) {
				echo '<input type="checkbox" id="' . esc_attr( $k ) . '" name="' . esc_attr( $k ) . '" value="1"' . checked( $v, '1', false ) . '>';
			} elseif ( 'area' === $f[1] ) {
				echo '<textarea id="' . esc_attr( $k ) . '" name="' . esc_attr( $k ) . '" rows="3" style="width:100%">' . esc_textarea( $v ) . '</textarea>';
			} else {
				echo '<input type="' . esc_attr( $f[1] ) . '" id="' . esc_attr( $k ) . '" name="' . esc_attr( $k ) . '" value="' . esc_attr( $v ) . '" style="width:100%"' . ( 'number' === $f[1] ? ' min="1" max="3"' : '' ) . '>';
			}
			echo '</p>';
		}
	}, 'post', 'normal', 'high' );
} );
add_action( 'save_post_post', function ( $post_id ) {
	if ( ! isset( $_POST['id_fields_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_POST['id_fields_nonce'] ), 'id_fields' )
		|| ! current_user_can( 'edit_post', $post_id ) || wp_is_post_revision( $post_id ) ) {
		return;
	}
	foreach ( id_fields() as $k => $f ) {
		$v = isset( $_POST[ $k ] ) ? sanitize_textarea_field( wp_unslash( $_POST[ $k ] ) ) : '';
		if ( '' === $v ) {
			delete_post_meta( $post_id, $k );
		} else {
			update_post_meta( $post_id, $k, $v );
		}
	}
} );

// Writer picture on the user profile.
function id_user_field( $user ) {
	echo '<table class="form-table"><tr><th><label for="id_picture">Writer picture</label></th><td><input type="url" class="regular-text" name="id_picture" id="id_picture" value="' . esc_attr( get_user_meta( $user->ID, 'id_picture', true ) ) . '"><p class="description">Paste the File URL of a square picture from the Media Library.</p></td></tr></table>';
}
add_action( 'show_user_profile', 'id_user_field' );
add_action( 'edit_user_profile', 'id_user_field' );
function id_user_save( $user_id ) {
	if ( current_user_can( 'edit_user', $user_id ) && isset( $_POST['id_picture'] ) ) {
		check_admin_referer( 'update-user_' . $user_id );
		update_user_meta( $user_id, 'id_picture', esc_url_raw( wp_unslash( $_POST['id_picture'] ) ) );
	}
}
add_action( 'personal_options_update', 'id_user_save' );
add_action( 'edit_user_profile_update', 'id_user_save' );

// Appearance > Breaking news bar.
add_action( 'admin_init', function () {
	register_setting( 'id_breaking', 'id_breaking', array( 'sanitize_callback' => function ( $v ) {
		return array(
			'on'   => empty( $v['on'] ) ? 0 : 1,
			'text' => sanitize_text_field( $v['text'] ?? '' ),
			'url'  => esc_url_raw( $v['url'] ?? '' ),
		);
	} ) );
} );
add_filter( 'option_page_capability_id_breaking', function () {
	return 'edit_theme_options';
} );
add_action( 'admin_menu', function () {
	add_theme_page( 'Breaking news bar', 'Breaking news bar', 'edit_theme_options', 'id-breaking', function () {
		$o = get_option( 'id_breaking', array() );
		echo '<div class="wrap"><h1>Breaking news bar</h1><form method="post" action="options.php">';
		settings_fields( 'id_breaking' );
		echo '<p><label><input type="checkbox" name="id_breaking[on]" value="1"' . checked( ! empty( $o['on'] ), true, false ) . '> Show the bar</label></p>';
		echo '<p><label>Text<br><input type="text" class="large-text" name="id_breaking[text]" value="' . esc_attr( $o['text'] ?? '' ) . '"></label></p>';
		echo '<p><label>Link (optional)<br><input type="url" class="large-text" name="id_breaking[url]" value="' . esc_attr( $o['url'] ?? '' ) . '"></label></p>';
		submit_button();
		echo '</form></div>';
	} );
} );

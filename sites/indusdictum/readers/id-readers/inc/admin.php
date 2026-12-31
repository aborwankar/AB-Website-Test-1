<?php
defined( 'ABSPATH' ) || exit;

/* ---------- Reader mail ---------- */

const IDR_TYPES = array( 'letter' => 'Letter to the editor', 'tip' => 'Tip', 'correction' => 'Error report', 'writeforus' => 'Write for us' );

add_action( 'init', function () {
	$caps = array_fill_keys( array( 'edit_post', 'read_post', 'delete_post', 'edit_posts', 'edit_others_posts', 'publish_posts',
		'read_private_posts', 'delete_posts', 'delete_others_posts', 'delete_published_posts', 'delete_private_posts',
		'edit_published_posts', 'edit_private_posts' ), 'manage_options' );
	$caps['create_posts'] = 'do_not_allow';
	register_post_type( 'idr_mail', array(
		'labels'          => array( 'name' => 'Reader mail', 'singular_name' => 'Reader mail', 'edit_item' => 'Reader mail', 'not_found' => 'Nothing yet.' ),
		'public'          => false,
		'show_ui'         => true,
		'show_in_rest'    => false,
		'menu_icon'       => 'dashicons-email-alt',
		'menu_position'   => 26,
		'supports'        => array( 'title', 'editor' ),
		'capability_type' => 'idr_mail',
		'capabilities'    => $caps,
		'map_meta_cap'    => false,
	) );
} );

function idr_add_mail( $remote, $time, $d ) {
	global $wpdb;
	if ( $wpdb->get_var( $wpdb->prepare( "SELECT post_id FROM $wpdb->postmeta WHERE meta_key = '_idr_remote' AND meta_value = %s LIMIT 1", $remote ) ) ) {
		return true;
	}
	$type = IDR_TYPES[ $d['type'] ] ?? 'Message';
	$name = sanitize_text_field( $d['name'] );
	$text = 'Name: ' . ( $name ? $name : 'not given' ) . "\nEmail: " . ( $d['email'] ? sanitize_email( $d['email'] ) : 'not given' )
		. "\nPage: " . esc_url_raw( $d['page'] ) . "\n\n" . sanitize_textarea_field( $d['message'] );
	$id   = wp_insert_post( wp_slash( array(
		'post_type'     => 'idr_mail',
		'post_status'   => 'private',
		'post_title'    => $type . ( $name ? " from $name" : '' ),
		'post_content'  => $text,
		'post_date_gmt' => gmdate( 'Y-m-d H:i:s', $time ),
		'post_date'     => get_date_from_gmt( gmdate( 'Y-m-d H:i:s', $time ) ),
		'meta_input'    => array( '_idr_remote' => $remote ),
	) ) );
	if ( $id ) {
		wp_mail( get_option( 'admin_email' ), idr_name() . ": $type", "Read it in wp-admin > Reader mail:\n" . admin_url( 'edit.php?post_type=idr_mail' ) );
	}
	return (bool) $id;
}

/* ---------- Comments screen ---------- */

function idr_add_report( $d ) {
	$c = get_comment( (int) $d['id'] );
	if ( $c && '1' === $c->comment_approved ) {
		$reason = sanitize_text_field( $d['reason'] );
		update_comment_meta( $c->comment_ID, '_idr_reports', (int) get_comment_meta( $c->comment_ID, '_idr_reports', true ) + 1 );
		update_comment_meta( $c->comment_ID, '_idr_reason', $reason );
		wp_mail( get_option( 'admin_email' ), idr_name() . ': a comment was reported', "Comment by {$c->comment_author}:\n{$c->comment_content}\n\nReason: $reason\n" . admin_url( 'comment.php?action=editcomment&c=' . $c->comment_ID ) );
	}
	return true;
}

add_filter( 'comment_row_actions', function ( $actions, $c ) {
	if ( current_user_can( 'moderate_comments' ) ) {
		$on               = get_comment_meta( $c->comment_ID, '_idr_pick', true );
		$url              = wp_nonce_url( admin_url( 'admin-post.php?action=idr_pick&c=' . $c->comment_ID ), 'idr_pick_' . $c->comment_ID );
		$actions['idrpick'] = '<a href="' . esc_url( $url ) . '">' . ( $on ? 'Remove Editor’s pick' : 'Editor’s pick' ) . '</a>';
	}
	return $actions;
}, 10, 2 );
add_action( 'admin_post_idr_pick', function () {
	$id = (int) ( $_GET['c'] ?? 0 );
	check_admin_referer( 'idr_pick_' . $id );
	$c = get_comment( $id );
	if ( ! $c || ! current_user_can( 'moderate_comments' ) ) {
		wp_die( 'Not allowed.' );
	}
	get_comment_meta( $id, '_idr_pick', true ) ? delete_comment_meta( $id, '_idr_pick' ) : add_comment_meta( $id, '_idr_pick', 1 );
	idr_touch( $c->comment_post_ID );
	wp_safe_redirect( wp_get_referer() ? wp_get_referer() : admin_url( 'edit-comments.php' ) );
	exit;
} );
add_filter( 'comment_text', function ( $text, $c = null ) {
	if ( is_admin() && $c ) {
		$notes = array_filter( array(
			get_comment_meta( $c->comment_ID, '_idr_signin', true ) ? 'Signed in: ' . get_comment_meta( $c->comment_ID, '_idr_signin', true ) : '',
			get_comment_meta( $c->comment_ID, '_idr_pick', true ) ? '★ Editor’s pick' : '',
			get_comment_meta( $c->comment_ID, '_idr_reports', true ) ? '⚑ Reported ' . (int) get_comment_meta( $c->comment_ID, '_idr_reports', true ) . '×: ' . get_comment_meta( $c->comment_ID, '_idr_reason', true ) : '',
		) );
		if ( $notes ) {
			$text .= '<p><em>' . esc_html( implode( ' · ', $notes ) ) . '</em></p>';
		}
	}
	return $text;
}, 20, 2 );

// Export and delete of one person's comments: Tools > Export / Erase Personal Data (built into WordPress).

/* ---------- Settings > ID Readers ---------- */

add_action( 'admin_menu', function () {
	add_options_page( 'ID Readers', 'ID Readers', 'manage_options', 'id-readers', 'idr_page' );
} );
function idr_page() {
	global $wpdb;
	$closed = (int) $wpdb->get_var( "SELECT COUNT(*) FROM $wpdb->posts WHERE post_type = 'post' AND post_status = 'publish' AND comment_status <> 'open'" );
	$last   = get_option( 'idr_last' );
	$from   = get_option( 'idr_index_from', 0 );
	echo '<div class="wrap"><h1>ID Readers - By Claude</h1>';
	echo '<p>Service: ' . ( $last ? ( $last['ok'] ? 'connected' : 'not answering (' . esc_html( $last['error'] ) . ')' ) . ', last call ' . esc_html( human_time_diff( $last['at'] ) ) . ' ago' : 'not called yet' ) . '.</p>';
	echo '<p>Search: ' . ( 'done' === $from ? 'all articles sent' : 'still sending articles' ) . '. Newsletter subscribers: ' . (int) get_option( 'idr_subscribers' ) . '.</p>';
	echo '<p>Fingerprint (not secret): <code>' . esc_html( hash( 'sha256', idr_key() ) ) . '</code></p>';
	echo '<p>Published articles with comments closed: <b>' . $closed . '</b>.</p>';
	$form = function ( $do, $label ) {
		echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" style="display:inline-block;margin-right:8px"><input type="hidden" name="action" value="idr_do"><input type="hidden" name="do" value="' . esc_attr( $do ) . '">';
		wp_nonce_field( 'idr_do' );
		submit_button( $label, 'secondary', 'submit', false );
		echo '</form>';
	};
	if ( $closed ) {
		$form( 'open', 'Open comments on all articles' );
	}
	$form( 'now', 'Collect now' );
	$form( 'polls', idr_polls_on() ? 'Switch polls off' : 'Switch polls on' );
	echo '<p>Polls are <b>' . ( idr_polls_on() ? 'on' : 'off' ) . '</b>.</p>';
	$form( 'alerts', idr_alerts_on() ? 'Switch alerts off' : 'Switch alerts on' );
	if ( idr_alerts_on() ) {
		$form( 'testalert', 'Send a test alert to everyone signed up' );
	}
	echo '<p>Alerts are <b>' . ( idr_alerts_on() ? 'on' : 'off' ) . '</b>. After switching, the public site shows it from its next full build.</p>';
	echo '<p>To close one article’s comments: edit it &gt; Discussion. To block words or people: Settings &gt; Discussion &gt; Disallowed comment keys.</p></div>';
}
add_action( 'admin_post_idr_do', function () {
	global $wpdb;
	check_admin_referer( 'idr_do' );
	if ( ! current_user_can( 'manage_options' ) ) {
		wp_die( 'Not allowed.' );
	}
	if ( 'open' === ( $_POST['do'] ?? '' ) ) {
		$ids = $wpdb->get_col( "SELECT ID FROM $wpdb->posts WHERE post_type = 'post' AND post_status = 'publish' AND comment_status <> 'open'" );
		// one query, so that nothing is re-saved and no site build starts
		$wpdb->query( "UPDATE $wpdb->posts SET comment_status = 'open' WHERE post_type = 'post' AND post_status = 'publish'" );
		foreach ( $ids as $id ) {
			clean_post_cache( (int) $id );
		}
		update_option( 'idr_threads', array_values( array_unique( array_merge( (array) get_option( 'idr_threads', array() ), array_map( 'intval', array_intersect( $ids, $wpdb->get_col( "SELECT DISTINCT comment_post_ID FROM $wpdb->comments WHERE comment_approved = '1' AND comment_type = 'comment'" ) ) ) ) ) ), false );
	}
	if ( 'polls' === ( $_POST['do'] ?? '' ) ) {
		update_option( 'idr_polls_on', idr_polls_on() ? 0 : 1 );
	}
	if ( 'alerts' === ( $_POST['do'] ?? '' ) ) {
		update_option( 'idr_alerts', idr_alerts_on() ? '0' : '1' );
		delete_option( 'idr_alert_queue' ); // nothing published while off is sent later
	}
	if ( 'testalert' === ( $_POST['do'] ?? '' ) && idr_alerts_on() ) {
		idr_call( '/wp/alert', array( 'id' => 'test-' . time(), 'title' => 'Test alert', 'body' => 'This is how a new essay will arrive.', 'url' => '/', 'topics' => apply_filters( 'idr_test_topics', array( 'all' ) ) ) );
	}
	idr_tick();
	wp_safe_redirect( admin_url( 'options-general.php?page=id-readers' ) );
	exit;
} );

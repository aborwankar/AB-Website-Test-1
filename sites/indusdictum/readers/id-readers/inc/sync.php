<?php
defined( 'ABSPATH' ) || exit;

add_filter( 'cron_schedules', function ( $s ) {
	$s['idr_5min'] = array( 'interval' => 300, 'display' => 'Every 5 minutes' );
	return $s;
} );
add_action( 'init', function () {
	if ( ! wp_next_scheduled( 'idr_tick' ) ) {
		wp_schedule_event( time() + 30, 'idr_5min', 'idr_tick' );
	}
} );
add_action( 'idr_tick', 'idr_tick' );

function idr_tick() {
	idr_collect();
	idr_push_queue();
	idr_index_queue();
	idr_daily();
}

/* ---------- What readers sent ---------- */

function idr_collect() {
	$r = idr_call( '/wp/pull' );
	if ( ! $r ) {
		return;
	}
	$done = array();
	foreach ( $r['items'] as $item ) {
		$d = $item['data'];
		if ( 'comment' === $item['kind'] ) {
			$ok = idr_add_comment( $item['id'], (int) ( $item['at'] / 1000 ), $d );
		} elseif ( 'form' === $item['kind'] ) {
			$ok = idr_add_mail( $item['id'], (int) ( $item['at'] / 1000 ), $d );
		} elseif ( 'report' === $item['kind'] ) {
			$ok = idr_add_report( $d );
		} else {
			$key = (string) get_comment_meta( (int) $d['id'], '_idr_stop', true );
			if ( $key && hash_equals( $key, (string) $d['key'] ) ) {
				delete_comment_meta( (int) $d['id'], '_idr_notify' );
			}
			$ok = true;
		}
		if ( $ok ) {
			$done[] = $item['id'];
		}
	}
	if ( $done ) {
		idr_call( '/wp/done', array( 'ids' => $done ) );
	}
	update_option( 'id_most_read', array_values( array_filter( array_map( 'intval', $r['top'] ), function ( $id ) {
		return 'publish' === get_post_status( $id );
	} ) ) );
	update_option( 'idr_subscribers', (int) $r['subscribers'], false );
	// warnings by mail, once a day each
	foreach ( array(
		'calls' => array( (int) $r['calls'] >= 30000, 'The readers’ service has had ' . (int) $r['calls'] . ' requests today. The free limit of 100,000 a day is shared by all your sites.' ),
		'subs'  => array( (int) $r['subscribers'] >= 250, 'The newsletter has ' . (int) $r['subscribers'] . ' subscribers. Brevo’s free plan sends 300 mails a day, codes and alerts included.' ),
	) as $k => $w ) {
		if ( $w[0] && get_option( "idr_warned_$k" ) !== wp_date( 'Y-m-d' ) ) {
			wp_mail( get_option( 'admin_email' ), idr_name() . ': a free limit is near', $w[1] );
			update_option( "idr_warned_$k", wp_date( 'Y-m-d' ), false );
		}
	}
}

function idr_add_comment( $remote, $time, $d ) {
	global $wpdb;
	if ( $wpdb->get_var( $wpdb->prepare( "SELECT comment_id FROM $wpdb->commentmeta WHERE meta_key = '_idr_remote' AND meta_value = %s LIMIT 1", $remote ) ) ) {
		return true;
	}
	$post = get_post( (int) $d['post'] );
	if ( ! $post || 'publish' !== $post->post_status || ! comments_open( $post ) ) {
		return true; // nowhere to put it
	}
	$parent = $d['parent'] ? get_comment( (int) $d['parent'] ) : null;
	if ( $parent && (int) $parent->comment_post_ID !== $post->ID ) {
		$parent = null;
	}
	$name  = sanitize_text_field( $d['name'] );
	$email = sanitize_email( $d['email'] );
	$text  = sanitize_textarea_field( $d['text'] );
	// Settings > Discussion > Disallowed comment keys blocks words and people
	$bad = wp_check_comment_disallowed_list( $name, $email, '', $text, '', '' );
	$id  = wp_insert_comment( wp_slash( array(
		'comment_post_ID'      => $post->ID,
		// replies go one level deep
		'comment_parent'       => $parent ? (int) ( $parent->comment_parent ? $parent->comment_parent : $parent->comment_ID ) : 0,
		'comment_author'       => $name,
		'comment_author_email' => $email,
		'comment_author_IP'    => '',
		'comment_content'      => $text,
		'comment_type'         => 'comment',
		'comment_approved'     => $bad ? 'spam' : 0,
		'comment_date'         => get_date_from_gmt( gmdate( 'Y-m-d H:i:s', $time ) ),
		'comment_date_gmt'     => gmdate( 'Y-m-d H:i:s', $time ),
	) ) );
	if ( ! $id ) {
		return false;
	}
	add_comment_meta( $id, '_idr_remote', $remote );
	add_comment_meta( $id, '_idr_signin', 'google' === $d['via'] ? 'Google' : 'Email code' );
	if ( $d['notify'] ) {
		add_comment_meta( $id, '_idr_notify', 1 );
		add_comment_meta( $id, '_idr_stop', bin2hex( random_bytes( 32 ) ) );
	}
	if ( ! $bad ) {
		wp_notify_moderator( $id );
	}
	return true;
}

/* ---------- Publishing approved threads ---------- */

function idr_thread( $post_id ) {
	$post = get_post( $post_id );
	if ( ! $post ) {
		return array( 'post' => $post_id, 'open' => false, 'comments' => array() );
	}
	$list    = array();
	$trusted = array();
	foreach ( get_comments( array( 'post_id' => $post_id, 'status' => 'approve', 'type' => 'comment', 'order' => 'ASC' ) ) as $c ) {
		$badge = '';
		if ( $c->user_id && (int) $c->user_id === (int) $post->post_author ) {
			$badge = 'Writer';
		} elseif ( $c->user_id && user_can( (int) $c->user_id, 'moderate_comments' ) ) {
			$badge = 'Staff';
		}
		$list[] = array(
			'id'     => (int) $c->comment_ID,
			'parent' => (int) $c->comment_parent,
			'name'   => $c->comment_author,
			'date'   => mysql2date( 'j M Y', $c->comment_date ),
			'ts'     => (int) strtotime( $c->comment_date_gmt . ' UTC' ),
			'text'   => html_entity_decode( wp_strip_all_tags( $c->comment_content ), ENT_QUOTES, 'UTF-8' ),
			'badge'  => $badge,
			'pick'   => (bool) get_comment_meta( $c->comment_ID, '_idr_pick', true ),
		);
		if ( $c->comment_author_email ) {
			$trusted[ hash( 'sha256', strtolower( $c->comment_author_email ) ) ] = 1;
		}
	}
	$open = 'publish' === $post->post_status && comments_open( $post );
	return array(
		'post'     => $post_id,
		'open'     => $open,
		'closed'   => $open ? '' : (string) get_post_meta( $post_id, '_idr_closed', true ),
		'comments' => $list,
		'trusted'  => array_slice( array_keys( $trusted ), -80 ),
	);
}

// Threads that changed in this request are sent when it ends; what fails is tried again by the timer.
function idr_touch( $post_id ) {
	global $idr_touched;
	if ( $post_id ) {
		$idr_touched[ (int) $post_id ] = true;
	}
}
add_action( 'shutdown', function () {
	global $idr_touched;
	if ( ! $idr_touched ) {
		return;
	}
	$queue = array_unique( array_merge( (array) get_option( 'idr_threads', array() ), array_keys( $idr_touched ) ) );
	update_option( 'idr_threads', array_values( $queue ), false );
	if ( count( $idr_touched ) <= 10 ) {
		idr_push_queue( array_keys( $idr_touched ) );
	}
}, 1 );
function idr_push_queue( $only = null ) {
	$queue = (array) get_option( 'idr_threads', array() );
	foreach ( array_slice( $only ? $only : $queue, 0, 15 ) as $post_id ) {
		if ( ! idr_call( '/wp/thread', idr_thread( (int) $post_id ) ) ) {
			break;
		}
		$queue = array_diff( (array) get_option( 'idr_threads', array() ), array( (int) $post_id ) );
		update_option( 'idr_threads', array_values( $queue ), false );
	}
}

function idr_tell( $id, $kind ) {
	$c   = get_comment( $id );
	$key = $c ? get_comment_meta( $id, '_idr_stop', true ) : '';
	if ( ! $c || ! $key || ! get_comment_meta( $id, '_idr_notify', true ) ) {
		return;
	}
	idr_call( '/wp/mail', array(
		'to'    => $c->comment_author_email,
		'kind'  => $kind,
		'id'    => (int) $id,
		'stop'  => $key,
		'title' => html_entity_decode( get_the_title( (int) $c->comment_post_ID ), ENT_QUOTES, 'UTF-8' ),
		'url'   => str_replace( '://wp.', '://', get_permalink( (int) $c->comment_post_ID ) ) . '#comments',
	) );
}
function idr_published( $c ) {
	if ( get_comment_meta( $c->comment_ID, '_idr_told', true ) ) {
		return;
	}
	add_comment_meta( $c->comment_ID, '_idr_told', 1 );
	idr_tell( (int) $c->comment_ID, 'published' );
	if ( $c->comment_parent ) {
		idr_tell( (int) $c->comment_parent, 'reply' );
	}
}
add_action( 'transition_comment_status', function ( $new, $old, $c ) {
	idr_touch( $c->comment_post_ID );
	if ( 'approved' === $new && 'approved' !== $old ) {
		idr_published( $c );
	}
}, 10, 3 );
// a reply written in wp-admin is born approved
add_action( 'wp_insert_comment', function ( $id, $c ) {
	if ( '1' === (string) $c->comment_approved ) {
		idr_touch( $c->comment_post_ID );
		if ( ! defined( 'WP_IMPORTING' ) ) {
			idr_published( $c );
		}
	}
}, 10, 2 );
add_action( 'edit_comment', function ( $id ) {
	$c = get_comment( $id );
	idr_touch( $c ? $c->comment_post_ID : 0 );
} );
add_action( 'deleted_comment', function ( $id, $c ) {
	idr_touch( $c->comment_post_ID );
}, 10, 2 );

/* ---------- Search ---------- */

add_action( 'post_updated', function ( $id, $after, $before ) {
	if ( 'post' !== $after->post_type ) {
		return;
	}
	if ( $after->comment_status !== $before->comment_status ) {
		update_post_meta( $id, '_idr_closed', 'closed' === $after->comment_status ? wp_date( 'j M Y' ) : '' );
		idr_touch( $id );
	}
}, 10, 3 );
add_action( 'wp_after_insert_post', function ( $id, $post ) {
	if ( 'post' === $post->post_type && ! wp_is_post_revision( $id ) && ! defined( 'WP_IMPORTING' ) ) {
		$q = (array) get_option( 'idr_reindex', array() );
		update_option( 'idr_reindex', array_values( array_unique( array_merge( $q, array( (int) $id ) ) ) ), false );
	}
}, 10, 2 );
add_action( 'before_delete_post', function ( $id ) {
	if ( 'post' === get_post_type( $id ) ) {
		$q   = (array) get_option( 'idr_reindex', array() );
		$q[] = (int) $id;
		update_option( 'idr_reindex', array_values( array_unique( $q ) ), false );
	}
} );

function idr_doc( $p ) {
	$slugs = array();
	foreach ( get_the_category( $p->ID ) as $c ) {
		$slugs[] = $c->slug;
		foreach ( get_ancestors( $c->term_id, 'category' ) as $a ) {
			$slugs[] = get_term( $a )->slug;
		}
	}
	$plain = function ( $s ) {
		return trim( preg_replace( '/\s+/u', ' ', html_entity_decode( wp_strip_all_tags( $s ), ENT_QUOTES, 'UTF-8' ) ) );
	};
	return array(
		'id'      => $p->ID,
		'title'   => $plain( get_the_title( $p ) ),
		'body'    => mb_substr( $plain( strip_shortcodes( str_replace( '<', ' <', $p->post_content ) ) ), 0, 30000 ),
		'url'     => wp_make_link_relative( get_permalink( $p ) ),
		'date'    => substr( $p->post_date, 0, 10 ),
		'section' => implode( ' ', array_unique( $slugs ) ),
		'writer'  => (string) get_the_author_meta( 'user_nicename', (int) $p->post_author ),
	);
}
function idr_index_send( $ids ) {
	$docs   = array();
	$remove = array();
	foreach ( $ids as $id ) {
		$p = get_post( $id );
		if ( $p && 'publish' === $p->post_status && ! $p->post_password ) {
			$docs[] = idr_doc( $p );
		} else {
			$remove[] = (int) $id;
		}
	}
	return (bool) idr_call( '/wp/index', array( 'docs' => $docs, 'remove' => $remove ) );
}
function idr_index_queue() {
	global $wpdb;
	$again = array_slice( (array) get_option( 'idr_reindex', array() ), 0, 50 );
	if ( $again && idr_index_send( $again ) ) {
		update_option( 'idr_reindex', array_values( array_diff( (array) get_option( 'idr_reindex', array() ), $again ) ), false );
	}
	// the first filling, a few batches at a time
	$from = get_option( 'idr_index_from', 0 );
	for ( $i = 0; $i < 4 && 'done' !== $from; $i++ ) {
		$ids = $wpdb->get_col( $wpdb->prepare( "SELECT ID FROM $wpdb->posts WHERE post_type = 'post' AND post_status = 'publish' AND ID > %d ORDER BY ID LIMIT 50", (int) $from ) );
		if ( $ids && ! idr_index_send( $ids ) ) {
			break;
		}
		$from = $ids ? (int) end( $ids ) : 'done';
		update_option( 'idr_index_from', $from, false );
	}
}

/* ---------- Once a day ---------- */

function idr_daily() {
	global $wpdb;
	if ( get_option( 'idr_day' ) === wp_date( 'Y-m-d' ) ) {
		return;
	}
	update_option( 'idr_day', wp_date( 'Y-m-d' ), false );
	// reader mail is kept for 12 months
	foreach ( get_posts( array( 'post_type' => 'idr_mail', 'post_status' => 'any', 'numberposts' => 100, 'fields' => 'ids', 'date_query' => array( array( 'before' => '12 months ago' ) ) ) ) as $id ) {
		wp_delete_post( $id, true );
	}
	// titles and dates, for search when the service is down
	$rows = $wpdb->get_results( "SELECT ID, post_title, post_date FROM $wpdb->posts WHERE post_type = 'post' AND post_status = 'publish' AND post_password = '' ORDER BY post_date DESC" );
	$out  = array();
	foreach ( $rows as $r ) {
		$out[] = array( html_entity_decode( $r->post_title, ENT_QUOTES, 'UTF-8' ), wp_make_link_relative( get_permalink( (int) $r->ID ) ), substr( $r->post_date, 0, 10 ) );
	}
	$dir = wp_upload_dir();
	file_put_contents( $dir['basedir'] . '/id-titles.json', wp_json_encode( $out ) );
}

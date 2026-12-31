<?php
// Sends one alert per new article, only once its public page really opens.
defined( 'ABSPATH' ) || exit;

// Off until this option is set to 1, so nothing goes out by accident.
function idr_alerts_on() {
	return '1' === (string) get_option( 'idr_alerts', '0' );
}
add_action( 'transition_post_status', function ( $new, $old, $p ) {
	if ( 'post' !== $p->post_type || 'publish' !== $new || 'publish' === $old || defined( 'WP_IMPORTING' ) || ! idr_alerts_on() ) {
		return;
	}
	if ( strtotime( $p->post_date_gmt . ' UTC' ) < time() - DAY_IN_SECONDS || get_post_meta( $p->ID, '_idr_alerted', true ) ) {
		return; // an old article put back is not news
	}
	$q          = (array) get_option( 'idr_alert_queue', array() );
	$q[ $p->ID ] = '';
	update_option( 'idr_alert_queue', $q, false );
}, 10, 3 );

add_action( 'idr_tick', function () {
	if ( ! idr_alerts_on() ) {
		return;
	}
	$q = (array) get_option( 'idr_alert_queue', array() );
	foreach ( array_slice( $q, 0, 1, true ) as $id => $next ) {
		$p = get_post( $id );
		if ( ! $p || 'publish' !== $p->post_status ) {
			unset( $q[ $id ] );
			break;
		}
		// ticked "No alert", or still not public after three days
		if ( get_post_meta( $p->ID, 'id_no_alert', true ) || strtotime( $p->post_date_gmt . ' UTC' ) < time() - 3 * DAY_IN_SECONDS ) {
			update_post_meta( $p->ID, '_idr_alerted', time() );
			unset( $q[ $id ] );
			break;
		}
		$path = wp_make_link_relative( get_permalink( $p ) );
		if ( '' === $next && 200 !== wp_remote_retrieve_response_code( wp_remote_head( 'https://' . idr_domain() . $path, array( 'timeout' => 10, 'redirection' => 0 ) ) ) ) {
			break; // the public copy is still being built: the next tick looks again
		}
		$topics = array( 'all', 'writer:' . get_the_author_meta( 'user_nicename', (int) $p->post_author ) );
		foreach ( get_the_category( $p->ID ) as $c ) {
			$topics[] = 'section:' . $c->slug;
		}
		$reply = (int) get_post_meta( $p->ID, 'id_reply_to', true );
		if ( $reply ) {
			$topics[] = 'reply:' . $reply;
		}
		$plain = function ( $s ) {
			return html_entity_decode( wp_strip_all_tags( $s ), ENT_QUOTES, 'UTF-8' );
		};
		// a site may choose its own (Dictum News: Top news and sections)
		$topics = apply_filters( 'idr_alert_topics', $topics, $p );
		if ( ! $topics ) {
			update_post_meta( $p->ID, '_idr_alerted', time() );
			unset( $q[ $id ] );
			break;
		}
		for ( $i = 0; $i < 10; $i++ ) {
			$r = idr_call( '/wp/alert', array(
				'id'     => 'post-' . $p->ID,
				'title'  => $plain( get_the_title( $p ) ),
				'body'   => $plain( get_the_author_meta( 'display_name', (int) $p->post_author ) ) . ': ' . $plain( get_the_excerpt( $p ) ),
				'url'    => $path,
				'topics' => $topics,
				'next'   => $next,
			) );
			if ( ! $r ) {
				break;
			}
			$next = (string) $r['next'];
			if ( '' === $next ) {
				update_post_meta( $p->ID, '_idr_alerted', time() );
				unset( $q[ $id ] );
				break;
			}
			$q[ $id ] = $next;
		}
	}
	update_option( 'idr_alert_queue', $q, false );
}, 20 );

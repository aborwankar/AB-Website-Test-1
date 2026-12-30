<?php
defined( 'ABSPATH' ) || exit;

// Polls: a "Poll" block with one question and 2 to 6 answers. Off unless switched on under Settings > ID Readers.

function idr_polls_on() {
	return (bool) get_option( 'idr_polls_on' );
}

// The closing day counts in full, in the site's time zone. 0 = never closes.
function idr_poll_closes( $date ) {
	if ( ! preg_match( '/^\d{4}-\d{2}-\d{2}$/', (string) $date ) ) {
		return 0;
	}
	$d = date_create_immutable( "$date 23:59:59", wp_timezone() );
	return $d ? $d->getTimestamp() * 1000 : 0;
}

// Returns null for a block that isn't ready to show.
function idr_poll_data( $attrs ) {
	$id      = preg_replace( '/[^a-z0-9]/', '', (string) ( $attrs['pid'] ?? '' ) );
	$answers = array_values( array_filter( array_map( 'trim', (array) ( $attrs['answers'] ?? array() ) ), 'strlen' ) );
	$q       = trim( (string) ( $attrs['question'] ?? '' ) );
	if ( strlen( $id ) < 8 || '' === $q || count( $answers ) < 2 ) {
		return null;
	}
	return array(
		'id'       => substr( $id, 0, 40 ),
		'question' => $q,
		'answers'  => array_slice( $answers, 0, 6 ),
		'closes'   => idr_poll_closes( $attrs['closes'] ?? '' ),
	);
}

function idr_poll_html( $attrs ) {
	$p = idr_poll_data( $attrs );
	if ( ! $p ) {
		return '';
	}
	$day  = $p['closes'] ? wp_date( 'j M Y', (int) ( $p['closes'] / 1000 ) ) : '';
	$out  = '<div class="idr-poll" data-poll="' . esc_attr( $p['id'] ) . '" data-closes="' . esc_attr( $p['closes'] ) . '" data-day="' . esc_attr( $day ) . '">';
	$out .= '<div class="idr-k">POLL</div><h3>' . esc_html( $p['question'] ) . '</h3><div class="idr-a">';
	foreach ( $p['answers'] as $a ) {
		$out .= '<button type="button" disabled>' . esc_html( $a ) . '</button>';
	}
	$out .= '</div><p class="idr-n" role="status">Results show after you vote' . ( $day ? ' · Closes ' . esc_html( $day ) : '' ) . '</p>';
	return $out . '<noscript><p class="idr-n">Turn on JavaScript to vote.</p></noscript></div>';
}

add_action( 'init', function () {
	if ( ! idr_polls_on() ) {
		return;
	}
	wp_register_script( 'idr-poll-block', plugins_url( 'poll-block.js', dirname( __DIR__ ) . '/id-readers.php' ), array( 'wp-blocks', 'wp-element', 'wp-components', 'wp-block-editor' ), '1.2', true );
	register_block_type( 'id-readers/poll', array(
		'api_version'     => 3,
		'title'           => 'Poll',
		'category'        => 'widgets',
		'editor_script'   => 'idr-poll-block',
		'attributes'      => array(
			'pid'      => array( 'type' => 'string', 'default' => '' ),
			'question' => array( 'type' => 'string', 'default' => '' ),
			'answers'  => array( 'type' => 'array', 'default' => array( '', '' ), 'items' => array( 'type' => 'string' ) ),
			'closes'   => array( 'type' => 'string', 'default' => '' ),
		),
		'render_callback' => 'idr_poll_html',
	) );
} );

/* ---------- Telling the service about each poll ---------- */

function idr_polls_in( $blocks, &$found ) {
	foreach ( $blocks as $b ) {
		if ( 'id-readers/poll' === $b['blockName'] ) {
			$p = idr_poll_data( $b['attrs'] );
			if ( $p ) {
				$found[ $p['id'] ] = array( 'id' => $p['id'], 'answers' => count( $p['answers'] ), 'closes' => $p['closes'] );
			}
		}
		idr_polls_in( $b['innerBlocks'], $found );
	}
}
function idr_poll_push() {
	foreach ( (array) get_option( 'idr_poll_queue', array() ) as $id => $p ) {
		if ( ! idr_call( '/wp/poll', $p ) ) {
			break;
		}
		$queue = (array) get_option( 'idr_poll_queue', array() );
		unset( $queue[ $id ] );
		update_option( 'idr_poll_queue', $queue, false );
	}
}
add_action( 'wp_after_insert_post', function ( $id, $post ) {
	if ( ! idr_polls_on() || wp_is_post_revision( $id ) || 'auto-draft' === $post->post_status || ! has_blocks( $post->post_content ) ) {
		return;
	}
	$found = array();
	idr_polls_in( parse_blocks( $post->post_content ), $found );
	if ( $found ) {
		update_option( 'idr_poll_queue', array_merge( (array) get_option( 'idr_poll_queue', array() ), $found ), false );
		idr_poll_push();
	}
}, 20, 2 );
add_action( 'idr_tick', 'idr_poll_push' );

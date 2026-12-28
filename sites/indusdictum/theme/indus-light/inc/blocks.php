<?php
/** The theme's own blocks. Each is drawn on the server; assets/editor.js shows them in the editor. */
defined( 'ABSPATH' ) || exit;
require __DIR__ . '/render.php';

add_action( 'init', function () {
	wp_register_script( 'id-editor', get_theme_file_uri( 'assets/editor.js' ),
		array( 'wp-blocks', 'wp-element', 'wp-block-editor', 'wp-components', 'wp-server-side-render' ), wp_get_theme()->get( 'Version' ), true );
	$str = function ( $d = '' ) {
		return array( 'type' => 'string', 'default' => $d );
	};
	$blocks = array(
		'masthead'      => array( 'Logo, search and dark mode', array() ),
		'breaking'      => array( 'Breaking news bar', array() ),
		'copyright'     => array( 'Copyright line', array() ),
		'stories'       => array( 'Story list', array(
			'source'   => $str( 'latest' ),
			'category' => $str(),
			'style'    => $str( 'cards' ),
			'heading'  => $str(),
			'empty'    => $str(),
			'count'    => array( 'type' => 'number', 'default' => 3 ),
		) ),
		'kicker'        => array( 'Article label', array( 'full' => array( 'type' => 'boolean', 'default' => false ) ) ),
		'byline'        => array( 'Writer and date', array( 'short' => array( 'type' => 'boolean', 'default' => false ) ) ),
		'lead-picture'  => array( 'Lead picture with caption', array() ),
		'tools'         => array( 'Reader tools', array() ),
		'old-note'      => array( 'Old article note', array() ),
		'key-points'    => array( 'Key points', array() ),
		'after-article' => array( 'Series and corrections', array() ),
		'comments'      => array( 'Comments', array() ),
		'related'       => array( 'Related stories', array() ),
		'subsections'   => array( 'Sub-section links', array() ),
		'writer-head'   => array( 'Writer picture and bio', array() ),
		'search-form'   => array( 'Search with filters', array() ),
		'saved'         => array( 'Saved articles', array() ),
		'updated'       => array( 'Last updated date', array() ),
		'entry'         => array( 'Live blog entry', array( 'time' => $str() ) ),
	);
	foreach ( $blocks as $name => $b ) {
		$fn = 'id_render_' . str_replace( '-', '_', $name );
		register_block_type( "id/$name", array(
			'api_version'           => 3,
			'title'                 => $b[0],
			'category'              => 'theme',
			'attributes'            => $b[1],
			'uses_context'          => array( 'postId' ),
			'editor_script_handles' => array( 'id-editor' ),
			'render_callback'       => $fn,
		) );
	}
} );

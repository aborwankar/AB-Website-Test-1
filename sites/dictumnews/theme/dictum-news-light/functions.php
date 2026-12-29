<?php
/** Dictum News Light - By Claude */
defined( 'ABSPATH' ) || exit;
foreach ( array( 'helpers', 'fields', 'blocks', 'perf' ) as $id_part ) {
	require __DIR__ . "/inc/$id_part.php";
}
add_action( 'after_setup_theme', function () {
	add_theme_support( 'post-thumbnails' );
	add_theme_support( 'automatic-feed-links' );
	add_editor_style( 'assets/site.css' );
} );
add_action( 'wp_enqueue_scripts', function () {
	$v = wp_get_theme()->get( 'Version' );
	wp_enqueue_style( 'id-site', get_theme_file_uri( 'assets/site.css' ), array(), $v );
	wp_enqueue_script( 'id-site', get_theme_file_uri( 'assets/site.js' ), array(), $v, array( 'strategy' => 'defer', 'in_footer' => true ) );
} );
// Set dark mode and text size before the page paints.
add_action( 'wp_head', function () {
	echo "<script>(function(d,s){try{if(s.idDark==='1')d.classList.add('id-dark');if(s.idFs)d.style.setProperty('--id-fs',s.idFs+'px')}catch(e){}})(document.documentElement,localStorage)</script>\n";
}, 1 );
// Browser-tab icon until a Site Icon is set in Settings > General.
add_action( 'wp_head', function () {
	if ( ! has_site_icon() ) {
		echo '<link rel="icon" type="image/svg+xml" href="' . esc_url( get_theme_file_uri( 'assets/img/monogram.svg' ) ) . '">' . "\n";
	}
} );
// Live blogs use their own template; page 2 onwards of the home page is a plain list.
add_filter( 'single_template_hierarchy', function ( $t ) {
	if ( has_term( 'live-blog', 'article_type' ) ) {
		array_unshift( $t, 'single-live.php' );
	}
	return $t;
} );
add_filter( 'frontpage_template_hierarchy', function ( $t ) {
	return is_paged() ? array() : $t;
} );

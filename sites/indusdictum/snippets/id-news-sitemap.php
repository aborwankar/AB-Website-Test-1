/**
 * WPCode title: ID News Sitemap - By Claude
 *
 * /news-sitemap.xml lists the articles of the last two days, for Google News.
 * WPCode: PHP Snippet, Run Everywhere. To undo, switch it off.
 */
add_action( 'parse_request', function ( $wp ) {
	if ( 'news-sitemap.xml' !== trim( (string) $wp->request, '/' ) ) {
		return;
	}
	status_header( 200 );
	header( 'Content-Type: application/xml; charset=UTF-8' );
	echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
	echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">' . "\n";
	$ids = get_posts( array(
		'fields'           => 'ids',
		'numberposts'      => 1000,
		'suppress_filters' => false,
		'date_query'       => array( array( 'after' => '2 days ago', 'column' => 'post_date_gmt' ) ),
	) );
	foreach ( $ids as $id ) {
		echo '<url><loc>' . esc_url( get_permalink( $id ) ) . '</loc><news:news><news:publication><news:name>Indus Dictum</news:name><news:language>en</news:language></news:publication>'
			. '<news:publication_date>' . esc_html( get_post_time( 'c', false, $id ) ) . '</news:publication_date>'
			. '<news:title>' . esc_html( html_entity_decode( get_the_title( $id ), ENT_QUOTES, 'UTF-8' ) ) . "</news:title></news:news></url>\n";
	}
	echo '</urlset>';
	exit;
} );

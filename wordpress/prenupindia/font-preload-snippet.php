// WPCode snippet "Preload first-screen fonts (front page) - By Claude" (PHP, Frontend only, priority 1).
// Preloads the 3 font files the first screen uses (Rammetto One, Karla 800, Montserrat) so they
// start downloading with the page instead of after the 90 KiB combined CSS arrives.
// If Elementor regenerates its Google font files the file names change: update or remove this.
add_action( 'wp_head', function () {
	if ( ! is_front_page() ) {
		return;
	}
	$base  = 'https://wp.prenupindia.com/wp-content/uploads/elementor/google-fonts/fonts/';
	$files = array(
		'rammettoone-ed306d1e.woff2',
		'karla-272db45c.woff2',
		'montserrat-49e242af.woff2',
	);
	foreach ( $files as $file ) {
		printf(
			'<link rel="preload" as="font" type="font/woff2" href="%s" crossorigin>' . "\n",
			esc_url( $base . $file )
		);
	}
}, 1 );

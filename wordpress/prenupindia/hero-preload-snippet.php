// WPCode snippet "Hero image preload at top of head (front page)" (PHP, Run Everywhere / Frontend only).
// Print the viewport tag before the preloads, so phones pick the phone image.
add_action( 'wp_head', function () {
	if ( ! is_front_page() ) {
		return;
	}
	echo '<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />' . "\n";
	add_filter( 'elementor/template/viewport_tag', '__return_empty_string' );
}, 0 );

// Preload the home page hero background image as early as possible.
// Priority 1 prints it near the top of <head>, before the large inline critical CSS.
// Phones (Elementor's mobile breakpoint, up to 767px) get the phone crop set as the
// section's mobile background; larger screens get the full image.
add_action( 'wp_head', function () {
	if ( ! is_front_page() ) {
		return;
	}
	printf(
		'<link rel="preload" as="image" href="%s" media="(max-width: 767px)" fetchpriority="high">' . "\n",
		esc_url( 'https://wp.prenupindia.com/wp-content/uploads/2026/12/wedding-550389_1280-edited-1.jpg' )
	);
	printf(
		'<link rel="preload" as="image" href="%s" media="(min-width: 768px)" fetchpriority="high">' . "\n",
		esc_url( 'https://wp.prenupindia.com/wp-content/uploads/2024/11/wedding-550389_1280-jpg.webp' )
	);
}, 1 );

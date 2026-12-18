// WPCode snippet "Hero image preload at top of head (front page)" (PHP, Run Everywhere / Frontend only).
// Replaces the existing snippet of the same name (id 37335 on wp.ankurborwankar.com).
// Preload the home page hero background (the LCP image) as early as possible.
// Priority 1 prints it near the top of <head>, before the stylesheets.
// Phones (up to 767px) get the phone AVIF; tablets and desktops get 3.avif, the file the hero
// CSS actually uses (the old snippet preloaded 3.jpg, so desktop downloaded both: +239 KB).
add_action( 'wp_head', function () {
	if ( ! is_front_page() ) {
		return;
	}
	printf(
		'<link rel="preload" as="image" type="image/avif" href="%s" media="(max-width: 767px)" fetchpriority="high">' . "\n",
		esc_url( 'https://wp.ankurborwankar.com/wp-content/uploads/2026/12/hero-mobile-1024.avif' )
	);
	printf(
		'<link rel="preload" as="image" type="image/avif" href="%s" media="(min-width: 768px)" fetchpriority="high">' . "\n",
		esc_url( 'https://wp.ankurborwankar.com/wp-content/uploads/2026/03/3.avif' )
	);
}, 1 );

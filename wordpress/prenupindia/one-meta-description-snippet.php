// WPCode title: One meta description per page - By Claude
// Rank Math already prints the description; stop the theme adding a second one.
add_filter( 'hello_elementor_description_meta_tag', '__return_false' );

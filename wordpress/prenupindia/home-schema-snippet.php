// WPCode title: Home page schema: package prices, no site search - By Claude
// Home page only. Adds the Shagun and Aashirwad prices to the business entry in Rank Math's
// schema, and removes SearchAction (the static site has no search).
// If a package price changes, change it here too.
add_filter( 'rank_math/json_ld', function ( $data ) {
	if ( ! is_array( $data ) || ! is_front_page() ) {
		return $data;
	}
	$offers = array();
	foreach ( array(
		array( 'Shagun', '19990', '/shagun-package/' ),
		array( 'Aashirwad', '39990', '/aashirwad-package/' ),
	) as $p ) {
		$offers[] = array(
			'@type'         => 'Offer',
			'name'          => $p[0],
			'price'         => $p[1],
			'priceCurrency' => 'INR',
			'url'           => home_url( $p[2] ),
		);
	}
	foreach ( $data as $key => $entity ) {
		if ( ! is_array( $entity ) || empty( $entity['@type'] ) ) {
			continue;
		}
		$types = (array) $entity['@type'];
		if ( in_array( 'LegalService', $types, true ) ) {
			$data[ $key ]['hasOfferCatalog'] = array(
				'@type'           => 'OfferCatalog',
				'name'            => 'Prenup & Quasi Prenup Packages',
				'itemListElement' => $offers,
			);
		}
		if ( in_array( 'WebSite', $types, true ) ) {
			unset( $data[ $key ]['potentialAction'] );
		}
	}
	return $data;
}, 1000 );

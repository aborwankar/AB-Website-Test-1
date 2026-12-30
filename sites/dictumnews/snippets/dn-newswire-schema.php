// DN Newswire Schema - By Claude (WPCode, Run Everywhere)
// Writers without a WordPress role (Dictum Newswire and partners) show as organisations.
add_filter( 'rank_math/json_ld', function ( $data ) {
	if ( ! is_singular( 'post' ) ) {
		return $data;
	}
	$u = get_userdata( (int) get_post_field( 'post_author', get_queried_object_id() ) );
	if ( ! $u || $u->roles ) {
		return $data;
	}
	foreach ( $data as $k => $node ) {
		if ( is_array( $node ) && 'Person' === ( $node['@type'] ?? '' ) && ( $node['name'] ?? '' ) === $u->display_name ) {
			$data[ $k ]['@type'] = 'Organization';
		}
	}
	return $data;
}, 99 );

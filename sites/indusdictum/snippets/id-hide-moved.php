/**
 * WPCode title: ID Hide Moved Articles - By Claude
 *
 * Sets the articles that moved to Dictum News to Private here, and points links in the
 * articles and pages that stay at dictumnews.com. Nothing is deleted.
 * Tools > ID Moved Articles: Check, Hide, Undo. WPCode: PHP Snippet, Run Everywhere.
 * The moved list is every published article on Dictum News with the same ID here.
 */
if ( ! function_exists( 'idh_run' ) ) {

	// id => path, from Dictum News. New articles written there have IDs from 33999 up.
	function idh_moved() {
		$out = array();
		for ( $page = 1; $page <= 40; $page++ ) {
			$r = wp_remote_get( "https://wp.dictumnews.com/wp-json/wp/v2/posts?per_page=100&_fields=id,link&orderby=id&order=asc&page=$page", array( 'timeout' => 60 ) );
			$rows = is_wp_error( $r ) ? null : json_decode( wp_remote_retrieve_body( $r ), true );
			if ( 200 !== wp_remote_retrieve_response_code( $r ) || ! is_array( $rows ) ) {
				return new WP_Error( 'idh', "Could not read page $page of the Dictum News list." );
			}
			foreach ( $rows as $row ) {
				if ( $row['id'] < 33999 ) {
					$out[ (int) $row['id'] ] = wp_parse_url( $row['link'], PHP_URL_PATH );
				}
			}
			if ( $page >= (int) wp_remote_retrieve_header( $r, 'x-wp-totalpages' ) ) {
				break;
			}
			usleep( 500000 );
		}
		return $out;
	}

	// Posts that stay and have links to moved articles: id => array( new content, number of links )
	function idh_links( $moved ) {
		global $wpdb;
		$paths = array();
		foreach ( $moved as $path ) {
			$paths[ trailingslashit( rawurldecode( $path ) ) ] = $path;
		}
		$rows = $wpdb->get_results( "SELECT ID, post_content FROM $wpdb->posts WHERE post_type IN ('post','page','wp_block') AND post_status IN ('publish','draft','pending','private') AND post_content LIKE '%href=%'" );
		$out  = array();
		foreach ( $rows as $p ) {
			if ( isset( $moved[ $p->ID ] ) ) {
				continue;
			}
			$n   = 0;
			$new = preg_replace_callback(
				'~href=(["\'])(?:https?://(?:wp\.|www\.)?indusdictum\.com)?(/\d{4}/\d{2}/\d{2}/[^"\'?#]+)([?#][^"\']*)?\1~i',
				function ( $m ) use ( $paths, &$n ) {
					$key = trailingslashit( rawurldecode( $m[2] ) );
					if ( ! isset( $paths[ $key ] ) ) {
						return $m[0];
					}
					$n++;
					return 'href=' . $m[1] . 'https://dictumnews.com' . $paths[ $key ] . ( isset( $m[3] ) ? $m[3] : '' ) . $m[1];
				},
				$p->post_content
			);
			if ( $n ) {
				$out[ (int) $p->ID ] = array( $new, $n );
			}
		}
		return $out;
	}

	function idh_set( $id, $data ) {
		global $wpdb;
		$wpdb->update( $wpdb->posts, $data, array( 'ID' => $id ) ); // direct, so dates stay as they are
		clean_post_cache( $id );
	}

	// Search index, title list and counts catch up
	function idh_after( $ids ) {
		global $wpdb;
		if ( function_exists( 'idr_index_send' ) ) {
			$left = array();
			foreach ( array_chunk( $ids, 100 ) as $chunk ) {
				if ( ! idr_index_send( $chunk ) ) {
					$left = array_merge( $left, $chunk );
				}
			}
			update_option( 'idr_reindex', array_values( array_unique( array_merge( (array) get_option( 'idr_reindex', array() ), $left ) ) ), false );
			delete_option( 'idr_day' );
			idr_daily();
		}
		foreach ( array( 'category', 'post_tag' ) as $tax ) {
			$tt = $wpdb->get_col( $wpdb->prepare( "SELECT term_taxonomy_id FROM $wpdb->term_taxonomy WHERE taxonomy = %s", $tax ) );
			wp_update_term_count_now( $tt, $tax );
		}
	}

	function idh_run( $step ) {
		global $wpdb;
		set_time_limit( 600 );
		if ( 'undo' === $step ) {
			$hidden = (array) get_option( 'idh_hidden', array() );
			$edited = (array) get_option( 'idh_edited', array() );
			foreach ( $hidden as $id ) {
				idh_set( $id, array( 'post_status' => 'publish' ) );
			}
			foreach ( $edited as $id ) {
				$orig = get_post_meta( $id, '_idh_orig', true );
				if ( $orig ) {
					idh_set( $id, array( 'post_content' => $orig ) );
					delete_post_meta( $id, '_idh_orig' );
				}
			}
			idh_after( $hidden );
			delete_option( 'idh_hidden' );
			delete_option( 'idh_edited' );
			return array( 'shown_again' => count( $hidden ), 'links_restored_in' => count( $edited ) );
		}
		$moved = idh_moved();
		if ( is_wp_error( $moved ) ) {
			return $moved;
		}
		// only a published article here, at the same address
		$ids = array();
		$odd = array();
		foreach ( $moved as $id => $path ) {
			$p = get_post( $id );
			if ( ! $p || 'post' !== $p->post_type || 'publish' !== $p->post_status ) {
				continue;
			}
			if ( rawurldecode( (string) wp_parse_url( get_permalink( $p ), PHP_URL_PATH ) ) === rawurldecode( $path ) ) {
				$ids[] = $id;
			} else {
				$odd[] = $id;
			}
		}
		$links  = idh_links( $moved );
		$report = array(
			'on_dictum_news' => count( $moved ),
			'to_hide'        => count( $ids ),
			'other_address'  => array_slice( $odd, 0, 10 ),
			'stay_published' => (int) wp_count_posts()->publish - count( $ids ),
			'links'          => array_sum( array_column( $links, 1 ) ),
			'posts_with_links' => count( $links ),
		);
		if ( 'hide' !== $step ) {
			return $report;
		}
		if ( count( $ids ) < 1600 || count( $ids ) > 1750 || $odd || get_option( 'idh_hidden' ) ) {
			return new WP_Error( 'idh', 'Not done: the list is not what was expected, or it has already run. ' . wp_json_encode( $report ) );
		}
		update_option( 'idh_hidden', $ids, false ); // saved first, so Undo works even if this stops half way
		update_option( 'idh_edited', array_keys( $links ), false );
		foreach ( $ids as $id ) {
			idh_set( $id, array( 'post_status' => 'private' ) );
		}
		foreach ( $links as $id => $l ) {
			add_post_meta( $id, '_idh_orig', wp_slash( get_post( $id )->post_content ), true );
			idh_set( $id, array( 'post_content' => $l[0] ) );
		}
		idh_after( array_merge( $ids, array_keys( $links ) ) );
		return $report;
	}

	add_action( 'rest_api_init', function () {
		register_rest_route( 'idhide/v1', '/run', array(
			'methods'             => 'POST',
			'permission_callback' => function () {
				return current_user_can( 'manage_options' );
			},
			'callback'            => function ( $req ) {
				$step = (string) $req->get_param( 'step' );
				return idh_run( in_array( $step, array( 'hide', 'undo' ), true ) ? $step : 'check' );
			},
		) );
	} );

	add_action( 'admin_menu', function () {
		add_management_page( 'ID Moved Articles', 'ID Moved Articles', 'manage_options', 'id-moved', function () {
			echo '<div class="wrap"><h1>Moved articles</h1>';
			if ( isset( $_POST['idh'] ) && check_admin_referer( 'idh' ) ) {
				$r = idh_run( sanitize_key( $_POST['idh'] ) );
				echo '<pre>' . esc_html( is_wp_error( $r ) ? $r->get_error_message() : wp_json_encode( $r, JSON_PRETTY_PRINT ) ) . '</pre>';
			}
			echo '<p>Hidden now: ' . count( (array) get_option( 'idh_hidden', array() ) ) . '</p><form method="post">';
			wp_nonce_field( 'idh' );
			echo '<button class="button" name="idh" value="check">Check</button> <button class="button button-primary" name="idh" value="hide">Hide</button> <button class="button" name="idh" value="undo">Undo</button></form></div>';
		} );
	} );
}

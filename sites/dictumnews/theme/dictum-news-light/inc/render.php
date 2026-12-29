<?php
defined( 'ABSPATH' ) || exit;

function id_pid( $block ) {
	return (int) ( $block->context['postId'] ?? get_the_ID() );
}
function id_render_masthead() {
	$img = function ( $f, $c, $w, $h ) {
		return '<img class="' . $c . '" src="' . esc_url( get_theme_file_uri( "assets/img/$f" ) ) . '" alt="Dictum News" width="' . $w . '" height="' . $h . '">';
	};
	return '<div class="id-mast"><div class="id-in"><a class="id-big" href="' . esc_url( home_url( '/' ) ) . '">' . $img( 'wordmark.svg', 'id-wm', 260, 73 ) . '</a>'
		. '<a class="id-small" href="' . esc_url( home_url( '/' ) ) . '">' . $img( 'monogram.svg', 'id-mono', 34, 40 ) . '</a>'
		. '<div class="id-r"><a class="id-btn" href="' . esc_url( home_url( '/?s=' ) ) . '" aria-label="Search"><span class="t">Search</span><span class="i" aria-hidden="true">⌕</span></a>'
		. '<button type="button" class="id-btn" data-dark aria-label="Dark mode">◐</button></div></div></div>';
}
function id_render_breaking() {
	$o = get_option( 'id_breaking', array() );
	if ( empty( $o['on'] ) || empty( $o['text'] ) ) {
		return '';
	}
	$t = esc_html( $o['text'] );
	if ( ! empty( $o['url'] ) ) {
		$t = '<a href="' . esc_url( $o['url'] ) . '">' . $t . '</a>';
	}
	return '<div class="id-bar" role="status"><b>Breaking</b> ' . $t . '</div>';
}
function id_render_copyright() {
	return '<p class="id-meta">© ' . esc_html( wp_date( 'Y' ) ) . ' Dictum News</p>';
}

/** Post IDs for one list. $used stops the front page repeating a story at the top. */
function id_story_ids( $a, &$used ) {
	$n    = max( 1, min( 200, (int) $a['count'] ) );
	$base = array( 'post_type' => 'post', 'post_status' => 'publish', 'fields' => 'ids', 'numberposts' => $n, 'ignore_sticky_posts' => true, 'suppress_filters' => false );
	switch ( $a['source'] ) {
		case 'lead':
			$ids = get_posts( $base + array( 'meta_key' => 'id_lead', 'meta_value' => '1' ) );
			$sticky = array_map( 'intval', (array) get_option( 'sticky_posts' ) );
			if ( ! $ids && $sticky ) {
				// nothing ticked: the newest sticky article that is not a cartoon
				$cartoons = get_category_by_slug( 'comic-strip' );
				$ids      = get_posts( $base + array( 'post__in' => $sticky, 'category__not_in' => $cartoons ? array( $cartoons->term_id ) : array() ) );
			}
			return $ids ? $ids : get_posts( $base );
		case 'picks':
			$ids = get_posts( $base + array( 'meta_key' => 'id_pick', 'orderby' => 'meta_value_num', 'order' => 'ASC', 'exclude' => $used ) );
			if ( count( $ids ) < $n ) {
				$fill = get_posts( array_merge( $base, array( 'numberposts' => $n - count( $ids ), 'exclude' => array_merge( $used, $ids ) ) ) );
				$ids  = array_merge( $ids, $fill );
			}
			return $ids;
		case 'category':
			return get_posts( $base + array( 'category_name' => $a['category'], 'exclude' => $used ) );
		case 'opinion':
			$typed = get_posts( $base + array( 'tax_query' => array( array( 'taxonomy' => 'article_type', 'field' => 'slug', 'terms' => array( 'opinion', 'editorial' ) ) ) ) );
			$rest  = get_posts( $base + array( 'author__not_in' => array( id_staff_id() ), 'tax_query' => array( array( 'taxonomy' => 'article_type', 'operator' => 'NOT EXISTS' ) ) ) );
			$ids   = array_unique( array_merge( $typed, $rest ) );
			usort( $ids, function ( $x, $y ) {
				return strcmp( get_post_field( 'post_date', $y ), get_post_field( 'post_date', $x ) );
			} );
			return array_slice( $ids, 0, $n );
		case 'cartoons':
			$ids = get_posts( $base + array( 'tax_query' => array( 'relation' => 'OR',
				array( 'taxonomy' => 'article_type', 'field' => 'slug', 'terms' => 'cartoon' ),
				array( 'taxonomy' => 'category', 'field' => 'slug', 'terms' => 'comic-strip' ) ) ) );
			return $ids;
		case 'live':
			return get_posts( $base + array( 'tax_query' => array( array( 'taxonomy' => 'article_type', 'field' => 'slug', 'terms' => 'live-blog' ) ) ) );
		case 'discussed':
			// comments from the last 30 days only, so an old count is never shown as news
			$c = get_comments( array( 'status' => 'approve', 'type' => 'comment', 'date_query' => array( array( 'after' => '30 days ago' ) ) ) );
			$t = array_count_values( wp_list_pluck( $c, 'comment_post_ID' ) );
			arsort( $t );
			return array_slice( array_map( 'intval', array_keys( $t ) ), 0, $n );
		case 'read':
			// filled by the readers' service (Phase 6); hidden until then
			return array_slice( array_map( 'intval', (array) get_option( 'id_most_read', array() ) ), 0, $n );
		default:
			return get_posts( $base + array( 'exclude' => $used ) );
	}
}
function id_card( $id, $style, $lead = false ) {
	$url   = esc_url( get_permalink( $id ) );
	$title = '<a href="' . $url . '">' . get_the_title( $id ) . '</a>';
	$by    = get_the_author_meta( 'display_name', get_post_field( 'post_author', $id ) );
	if ( id_staff_id() === (int) get_post_field( 'post_author', $id ) ) {
		$by = 'Dictum Newswire';
	}
	$n    = (int) get_comments_number( $id );
	$meta = '<div class="id-meta">' . esc_html( $by ) . ' · ' . esc_html( id_date( $id ) ) . ( $n ? ' · 💬 ' . $n : '' ) . '</div>';
	if ( 'list' === $style || 'numbered' === $style ) {
		return '<li><div>' . $title . ( 'list' === $style ? '<div class="id-meta">' . esc_html( id_date( $id ) ) . '</div>' : '' ) . '</div></li>';
	}
	if ( 'writers' === $style ) {
		return '<div class="id-op">' . id_writer_picture( (int) get_post_field( 'post_author', $id ) ) . '<h3>' . $title . '</h3><div class="id-meta">' . esc_html( $by ) . '</div></div>';
	}
	$lab = '<div class="id-lab">' . esc_html( id_label( $id ) ) . '</div>';
	if ( $lead ) {
		$sum = has_excerpt( $id ) ? '<p class="id-sum">' . esc_html( get_the_excerpt( $id ) ) . '</p>' : '';
		return '<div class="id-leadstory">' . id_picture( $id, 'id-960', '(min-width:900px) 580px, 100vw', true ) . $lab . '<h2>' . $title . '</h2>' . $sum . $meta . '</div>';
	}
	return '<div class="id-card">' . ( 'text' === $style ? '' : id_picture( $id ) ) . $lab . '<h3>' . $title . '</h3>' . $meta . '</div>';
}
function id_render_stories( $a ) {
	static $used = array();
	$ids  = id_story_ids( $a, $used );
	$head = $a['heading'] ? '<h2>' . esc_html( $a['heading'] ) . '</h2>' : '';
	if ( ! $ids ) {
		return $a['empty'] ? '<p>' . esc_html( $a['empty'] ) . '</p>' : '';
	}
	_prime_post_caches( $ids );
	if ( in_array( $a['source'], array( 'lead', 'picks', 'category' ), true ) ) {
		$used = array_merge( $used, $ids );
	}
	$out = '';
	foreach ( array_values( $ids ) as $i => $id ) {
		$style = ( 'picks' === $a['source'] && $i > 0 ) ? 'text' : $a['style'];
		if ( 'category' === $a['source'] && $i > 0 ) {
			$style = 'text';
		}
		$out .= id_card( $id, $style, 'lead' === $a['source'] );
	}
	if ( 'lead' === $a['source'] ) {
		return $out;
	}
	if ( 'list' === $a['style'] || 'numbered' === $a['style'] ) {
		$tag = 'numbered' === $a['style'] ? 'ol' : 'ul';
		return '<div>' . $head . "<$tag class=\"id-list id-{$a['style']}\">$out</$tag></div>";
	}
	$wrap = array( 'writers' => 'id-g id-c4', 'category' => 'id-g id-c3', 'picks' => 'id-picks' );
	$cls  = $wrap[ 'writers' === $a['style'] ? 'writers' : $a['source'] ] ?? '';
	if ( 'category' === $a['source'] && 1 === (int) $a['count'] ) {
		$cls = ''; // a single story sits in its own column
	}
	return '<div class="' . $cls . '">' . $head . $out . '</div>';
}

function id_render_kicker( $a, $c, $block ) {
	$id  = id_pid( $block );
	$out = esc_html( id_label( $id ) );
	$cat = id_primary_category( $id );
	if ( $a['full'] && $cat ) {
		$out .= ' · <a href="' . esc_url( get_category_link( $cat ) ) . '">' . esc_html( $cat->name ) . '</a>';
	}
	return '<div class="id-lab">' . $out . '</div>';
}
function id_render_byline( $a, $c, $block ) {
	$id     = id_pid( $block );
	$author = (int) get_post_field( 'post_author', $id );
	$name   = id_staff_id() === $author ? 'Dictum Newswire' : get_the_author_meta( 'display_name', $author );
	$link   = '<a class="id-lk" href="' . esc_url( get_author_posts_url( $author ) ) . '">' . esc_html( $name ) . '</a>';
	if ( $a['short'] ) {
		return '<div class="id-meta">' . $link . ' · ' . esc_html( id_date( $id ) ) . '</div>';
	}
	$out = 'By ' . $link . '<br>Published <time datetime="' . esc_attr( get_the_date( 'c', $id ) ) . '">' . esc_html( id_date( $id, 'j M Y, g:i a' ) ) . '</time> IST';
	if ( get_post_modified_time( 'U', true, $id ) - get_post_time( 'U', true, $id ) > HOUR_IN_SECONDS
		&& get_post_modified_time( 'Y-m-d', true, $id ) > '2026-12-29' ) { // ignore changes made by the move itself
		$out .= ' · Updated ' . esc_html( get_the_modified_date( 'j M Y, g:i a', $id ) ) . ' IST';
	}
	$words = str_word_count( wp_strip_all_tags( get_post_field( 'post_content', $id ) ) );
	return '<div class="id-meta id-byline">' . $out . ' · ' . max( 1, (int) round( $words / 220 ) ) . ' min read</div>';
}
function id_render_lead_picture( $a, $c, $block ) {
	$id  = id_pid( $block );
	$img = id_picture( $id, 'id-960', '(min-width:900px) 820px, 100vw', true );
	// Skip it when the article already opens with the same picture.
	$thumb = (int) get_post_thumbnail_id( $id );
	if ( ! $img || preg_match( '/wp-image-' . $thumb . '\b/', substr( get_post_field( 'post_content', $id ), 0, 900 ) ) ) {
		return '';
	}
	$cap    = get_post_meta( $id, 'id_caption', true );
	$old    = get_post_meta( $id, '_cc_featured_image_caption', true ); // the old site's caption and source
	$old    = is_array( $old ) ? $old : array();
	$source = $old['source_text'] ?? '';
	if ( ! $cap ) {
		$cap = $old['caption_text'] ?? '';
	}
	if ( ! $cap ) {
		$cap = wp_get_attachment_caption( $thumb );
	}
	$credit = get_post_meta( $id, 'id_credit', true );
	$credit = $credit ? $credit : $source;
	$text   = trim( wp_strip_all_tags( (string) $cap ) . ( $cap && $credit ? ' · ' : '' ) . $credit );
	return '<figure class="id-head id-lead-pic">' . $img . ( $text ? '<figcaption>' . esc_html( $text ) . '</figcaption>' : '' ) . '</figure>';
}
function id_render_tools( $a, $c, $block ) {
	$id = id_pid( $block );
	$u  = rawurlencode( get_permalink( $id ) );
	$t  = rawurlencode( html_entity_decode( get_the_title( $id ), ENT_QUOTES, 'UTF-8' ) );
	return '<div class="id-tools" data-id="' . $id . '"><button type="button" data-act="share" hidden>Share</button>'
		. '<a href="https://wa.me/?text=' . $t . '%20' . $u . '" rel="noopener">WhatsApp</a>'
		. '<a href="https://twitter.com/intent/tweet?text=' . $t . '&amp;url=' . $u . '" rel="noopener">X</a>'
		. '<a href="https://www.facebook.com/sharer/sharer.php?u=' . $u . '" rel="noopener">Facebook</a>'
		. '<a href="mailto:?subject=' . $t . '&amp;body=' . $u . '">Email</a>'
		. '<button type="button" data-act="copy">Copy link</button><button type="button" data-act="print">Print</button>'
		. '<button type="button" data-act="bigger" aria-label="Larger text">A+</button><button type="button" data-act="smaller" aria-label="Smaller text">A−</button>'
		. '<button type="button" data-act="listen" aria-pressed="false" hidden>▶ Listen</button><button type="button" data-act="save" aria-pressed="false">Save</button></div>';
}
function id_render_old_note( $a, $c, $block ) {
	$years = (int) floor( ( time() - get_post_time( 'U', true, id_pid( $block ) ) ) / YEAR_IN_SECONDS );
	return $years >= 2 ? '<p class="id-note">This article is more than ' . $years . ' years old.</p>' : '';
}
function id_render_key_points( $a, $c, $block ) {
	$lines = array_filter( array_map( 'trim', explode( "\n", (string) get_post_meta( id_pid( $block ), 'id_keypoints', true ) ) ) );
	if ( ! $lines ) {
		return '';
	}
	return '<aside class="id-key"><b>Key points</b><ul><li>' . implode( '</li><li>', array_map( 'esc_html', $lines ) ) . '</li></ul></aside>';
}
function id_render_after_article( $a, $c, $block ) {
	$id  = id_pid( $block );
	$out = '';
	$fix = get_post_meta( $id, 'id_correction', true );
	if ( $fix ) {
		$out .= '<p class="id-note"><b>Correction:</b> ' . esc_html( $fix ) . '</p>';
	}
	$series = get_the_term_list( $id, 'series', '<p class="id-meta">Series: ', ', ', '</p>' );
	if ( $series && ! is_wp_error( $series ) ) {
		$out .= $series;
	}
	return $out . '<p class="id-meta"><a class="id-lk" href="' . esc_url( home_url( '/contact/' ) ) . '">Report an error</a></p>';
}
function id_render_comments( $a, $c, $block ) {
	$id  = id_pid( $block );
	$all = get_comments( array( 'post_id' => $id, 'status' => 'approve', 'type' => 'comment', 'order' => 'ASC' ) );
	if ( ! $all ) {
		return ''; // the comment form arrives with the readers' service (Phase 6)
	}
	$author = (int) get_post_field( 'post_author', $id );
	$kids   = array();
	$ids    = wp_list_pluck( $all, 'comment_ID' );
	foreach ( $all as $m ) {
		$p = $m->comment_parent && in_array( $m->comment_parent, $ids, true ) ? $m->comment_parent : 0;
		$kids[ $p ][] = $m;
	}
	$one = function ( $m, $reply ) use ( $author ) {
		$badge = (int) $m->user_id === $author && $author ? '<span class="id-badge">Writer</span>' : '';
		return '<div class="id-cm' . ( $reply ? ' re' : '' ) . '"><b>' . esc_html( $m->comment_author ) . '</b>' . $badge . ' <span class="id-meta">· ' . esc_html( mysql2date( 'j M Y', $m->comment_date ) ) . '</span>' . wpautop( esc_html( wp_strip_all_tags( $m->comment_content ) ) ) . '</div>';
	};
	// replies are shown one level deep
	$walk = function ( $parent ) use ( &$walk, $kids, $one ) {
		$out = '';
		foreach ( $kids[ $parent ] ?? array() as $m ) {
			$out .= $one( $m, true ) . $walk( $m->comment_ID );
		}
		return $out;
	};
	$out = '';
	foreach ( $kids[0] ?? array() as $m ) {
		$out .= $one( $m, false ) . $walk( $m->comment_ID );
	}
	return '<details class="id-comments" id="comments"><summary>💬 Comments (' . count( $all ) . ')</summary>' . $out . '</details>';
}
function id_render_related( $a, $c, $block ) {
	$id   = id_pid( $block );
	$base = array( 'fields' => 'ids', 'numberposts' => 3, 'exclude' => array( $id ), 'date_query' => array( array( 'before' => get_post_field( 'post_date', $id ) ) ) );
	$tags = wp_get_post_tags( $id, array( 'fields' => 'ids' ) );
	$ids  = $tags ? get_posts( $base + array( 'tag__in' => $tags ) ) : array();
	$cat  = id_primary_category( $id );
	if ( count( $ids ) < 3 && $cat ) {
		$more = get_posts( array_merge( $base, array( 'numberposts' => 3 - count( $ids ), 'cat' => $cat->term_id, 'exclude' => array_merge( array( $id ), $ids ) ) ) );
		$ids  = array_merge( $ids, $more );
	}
	if ( ! $ids ) {
		return '';
	}
	_prime_post_caches( $ids );
	$out = '';
	foreach ( $ids as $r ) {
		$out .= id_card( $r, 'cards' );
	}
	return '<section class="id-sec"><h2>Related</h2><div class="id-g id-c3">' . $out . '</div></section>';
}
function id_render_subsections() {
	$t = get_queried_object();
	if ( ! $t instanceof WP_Term ) {
		return '';
	}
	$kids = get_categories( array( 'parent' => $t->term_id ) );
	if ( ! $kids && $t->parent ) {
		$kids = get_categories( array( 'parent' => $t->parent ) );
	}
	$out = '';
	foreach ( $kids as $k ) {
		$out .= '<a href="' . esc_url( get_category_link( $k ) ) . '"' . ( $k->term_id === $t->term_id ? ' aria-current="page"' : '' ) . '>' . esc_html( $k->name ) . '</a>';
	}
	return $out ? '<nav class="id-subs" aria-label="Sub-sections">' . $out . '</nav>' : '';
}
function id_render_writer_head() {
	$u = get_queried_object();
	if ( ! $u instanceof WP_User ) {
		return '';
	}
	$name = id_staff_id() === $u->ID ? 'Dictum Newswire' : $u->display_name;
	$bio  = get_the_author_meta( 'description', $u->ID );
	return '<div class="id-writer">' . id_writer_picture( $u->ID ) . '<h1>' . esc_html( $name ) . '</h1>' . ( $bio ? wpautop( esc_html( $bio ) ) : '' )
		. '<p class="id-meta"><a class="id-lk" href="' . esc_url( get_author_feed_link( $u->ID ) ) . '">RSS feed</a></p></div>';
}
function id_render_search_form() {
	$q    = function ( $k ) {
		return isset( $_GET[ $k ] ) ? sanitize_text_field( wp_unslash( $_GET[ $k ] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
	};
	$opt  = function ( $v, $label, $sel ) {
		return '<option value="' . esc_attr( $v ) . '"' . selected( (string) $v, $sel, false ) . '>' . esc_html( $label ) . '</option>';
	};
	$cats = $opt( '', 'All sections', $q( 'category_name' ) );
	foreach ( get_categories() as $c ) {
		$cats .= $opt( $c->slug, $c->name, $q( 'category_name' ) );
	}
	$who = $opt( '', 'All writers', $q( 'author_name' ) );
	foreach ( get_users( array( 'has_published_posts' => array( 'post' ), 'orderby' => 'display_name' ) ) as $u ) {
		$who .= $opt( $u->user_nicename, id_staff_id() === $u->ID ? 'Dictum Newswire' : $u->display_name, $q( 'author_name' ) );
	}
	$years = $opt( '', 'Any year', $q( 'year' ) );
	for ( $y = (int) wp_date( 'Y' ); $y >= 2016; $y-- ) {
		$years .= $opt( $y, $y, $q( 'year' ) );
	}
	return '<form class="id-search" role="search" action="' . esc_url( home_url( '/' ) ) . '"><input type="search" name="s" aria-label="Search" placeholder="Search Dictum News" value="' . esc_attr( get_search_query( false ) ) . '">'
		. '<select name="category_name" aria-label="Section">' . $cats . '</select><select name="author_name" aria-label="Writer">' . $who . '</select><select name="year" aria-label="Year">' . $years . '</select><button class="id-btn solid">Search</button></form>';
}
function id_render_saved() {
	return '<p class="id-meta">Saved on this device only.</p><ul class="id-list" data-saved><li>Nothing saved yet.</li></ul>';
}
function id_render_updated( $a, $c, $block ) {
	return '<p class="id-meta">Last updated ' . esc_html( get_the_modified_date( 'j M Y', id_pid( $block ) ) ) . '</p>';
}
function id_render_entry( $a, $content ) {
	$ts = $a['time'] ? date_create( $a['time'], wp_timezone() ) : false;
	if ( ! $ts ) {
		return '<div class="id-entry">' . $content . '</div>';
	}
	$anchor = 'at-' . $ts->format( 'Ymd-Hi' );
	return '<div class="id-entry" id="' . $anchor . '"><a class="id-time" href="#' . $anchor . '">' . esc_html( $ts->format( 'j M, g:i a' ) ) . ' IST</a>' . $content . '</div>';
}

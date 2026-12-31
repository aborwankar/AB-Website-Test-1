<?php
/** The Cover's blocks, drawn on the server. */
defined( 'ABSPATH' ) || exit;

function idc_writer( $id ) {
	$u = (int) get_post_field( 'post_author', $id );
	return array( $u, id_staff_id() === $u ? 'Indus Dictum Staff' : get_the_author_meta( 'display_name', $u ) );
}
function idc_minutes( $id ) {
	return max( 1, (int) round( str_word_count( wp_strip_all_tags( strip_shortcodes( get_post_field( 'post_content', $id ) ) ) ) / 220 ) );
}
/** The ticked lead essay, else the newest. */
function idc_lead() {
	static $id = null;
	if ( null === $id ) {
		$base = array( 'numberposts' => 1, 'fields' => 'ids', 'ignore_sticky_posts' => true );
		$ids  = get_posts( $base + array( 'meta_key' => 'id_lead', 'meta_value' => '1' ) );
		$ids  = $ids ? $ids : get_posts( $base );
		$id   = $ids ? (int) $ids[0] : 0;
	}
	return $id;
}
function idc_alerts_on() {
	return '1' === (string) get_option( 'idr_alerts', '0' );
}
function idc_wordmark( $w ) {
	return '<span class="wm" role="img" aria-label="Indus Dictum" style="width:' . $w . '"></span>';
}

function idc_render_masthead() {
	$home  = esc_url( home_url( '/' ) );
	$title = '';
	if ( is_front_page() && idc_lead() ) {
		$title = 'This week: ' . idc_plain_title( idc_lead() );
	} elseif ( is_singular() ) {
		$title = idc_plain_title( get_queried_object_id() );
	}
	$article = is_singular( 'post' ) && idc_has_cover();
	$alerts  = idc_alerts_on() ? '<button type="button" data-open="alerts">Alerts</button>' : '';
	$menu    = '<button type="button" data-open="idc-menu">Menu</button>';
	return '<div class="top">' . $menu . '<a href="' . $home . '">' . idc_wordmark( '' ) . '</a><span>' . $alerts . '</span></div>'
		. '<div class="bar"><a href="' . $home . '" aria-label="Indus Dictum, front page"><span class="mono"></span></a><b>' . esc_html( $title ) . '</b>'
		. ( $article ? '<button type="button" data-act="listen" hidden><span>Listen</span></button><button type="button" data-act="size" aria-label="Text size">Aa</button>' : $alerts . $menu ) . '</div>';
}

/** Menu, alerts panel and the hidden button the display menu (a snippet) hangs from. */
function idc_render_panels() {
	$subjects = '';
	$cats     = get_categories( array( 'slug' => array_keys( idc_subjects() ), 'hide_empty' => true, 'pad_counts' => true ) );
	$by       = array();
	foreach ( $cats as $c ) {
		$by[ $c->slug ] = $c;
	}
	foreach ( array_keys( idc_subjects() ) as $slug ) {
		if ( isset( $by[ $slug ] ) ) {
			$subjects .= '<a href="' . esc_url( get_category_link( $by[ $slug ] ) ) . '">' . esc_html( $by[ $slug ]->name ) . '</a> ';
		}
	}
	$link = function ( $path, $text ) {
		return '<a href="' . esc_url( home_url( $path ) ) . '">' . $text . '</a>';
	};
	$x = '<button type="button" data-close>Close</button>';
	$out = '<dialog id="idc-menu" aria-label="Menu"><div class="x">' . idc_wordmark( '190px' ) . $x . '</div><div class="cols"><nav class="big" aria-label="Subjects">' . $subjects . '</nav><div class="side">'
		. '<form role="search" action="' . esc_url( home_url( '/' ) ) . '"><label for="idc-q">Search every essay</label><input id="idc-q" type="search" name="s" placeholder="A writer, a subject, a phrase"></form>'
		. $link( '/#writers', 'Writers' ) . $link( '/archive/', 'All covers, by month' ) . $link( '/saved/', 'Saved essays' ) . $link( '/write-for-us/', 'Write for us' )
		. '<a href="https://dictumnews.com/">Dictum News</a><button type="button" data-display>Display: light or dark</button></div></div></dialog>'
		. '<button type="button" class="idc-dp" data-dark tabindex="-1" aria-hidden="true"></button><div id="say" role="status"></div>';
	if ( idc_alerts_on() ) {
		$out .= '<dialog id="alerts" aria-label="Alerts"><h2>Get an alert when an essay is published</h2><form data-alerts>'
			. '<label><input type="checkbox" name="all" checked>Every new essay</label><label><input type="checkbox" name="writers">Only writers I follow</label><label><input type="checkbox" name="replies">Replies to essays I have read</label>'
			. '<button class="btn" type="submit">Turn on alerts</button> <button type="button" data-alerts-off hidden>Switch alerts off</button><p data-alerts-msg role="status"></p></form><p>On an iPhone, add Indus Dictum to your Home Screen first. You can switch alerts off here at any time.</p><p>' . $x . '</p></dialog>';
	}
	return $out;
}

/** The cover of an essay, for the front page and the article. */
function idc_cover( $id, $front ) {
	$art  = idc_art( $id );
	$dye  = idc_dyes()[ idc_dye( $id ) ];
	$attr = 'class="cover"';
	if ( 'special' === $art ) {
		$slug = get_post_field( 'post_name', $id );
		idc_script( 'idc-draw-' . $slug, "draw/$slug.js" );
		$plate = '<canvas class="flw" role="img" aria-label="Drawing: ' . esc_attr( idc_plain_title( $id ) ) . '"></canvas>';
	} elseif ( 'photo' === $art ) {
		$attr  = 'class="cover pic" style="--cv:' . $dye[1] . '"';
		$plate = idc_photo( $id, 'id-960', '(min-width:1600px) 1600px, (min-width:760px) 57vw, 100vw', true );
	} else {
		$attr  = 'class="cover pic" style="--cv:' . $dye[1] . '"';
		$plate = idc_canvas( $id, $dye[1], 'plate draw' );
	}
	list( $u, $name ) = idc_writer( $id );
	$sum  = has_excerpt( $id ) ? '<p>' . esc_html( html_entity_decode( get_the_excerpt( $id ), ENT_QUOTES, 'UTF-8' ) ) . '</p>' : '';
	$mins = idc_minutes( $id );
	$long = mb_strlen( idc_plain_title( $id ) ) > 36 ? ' class="long"' : '';
	if ( $front ) {
		$role = get_user_meta( $u, 'id_role', true );
		$by   = esc_html( $name ) . ( $role ? ', ' . esc_html( $role ) : '' );
		$foot = '<a href="' . esc_url( get_permalink( $id ) ) . '"><span class="lines">Read this week’s essay, ' . $mins . ' ' . _n( 'minute', 'minutes', $mins ) . '</span></a>';
	} else {
		$cat  = idc_subject( $id );
		$by   = '<a href="' . esc_url( get_author_posts_url( $u ) ) . '">' . esc_html( $name ) . '</a><br><time datetime="' . esc_attr( get_the_date( 'c', $id ) ) . '">' . esc_html( get_the_date( 'j F Y', $id ) ) . '</time>, '
			. $mins . ' ' . _n( 'minute', 'minutes', $mins ) . ( $cat ? ', <a href="' . esc_url( get_category_link( $cat ) ) . '">' . esc_html( $cat->name ) . '</a>' : '' );
		$cap  = get_post_meta( $id, 'id_caption', true );
		$old  = get_post_meta( $id, '_cc_featured_image_caption', true );
		$old  = is_array( $old ) ? $old : array();
		$cred = get_post_meta( $id, 'id_credit', true );
		$cred = $cred ? $cred : ( $old['source_text'] ?? '' );
		$cap  = $cap ? $cap : ( $old['caption_text'] ?? wp_get_attachment_caption( (int) get_post_thumbnail_id( $id ) ) );
		$text = trim( wp_strip_all_tags( (string) $cap ) . ( $cap && $cred ? ' · ' : '' ) . $cred );
		$foot = 'photo' === $art && $text ? '<small class="credit">' . esc_html( $text ) . '</small>' : '';
	}
	return '<section ' . $attr . '>' . $plate . '<div class="say"><h1' . $long . '>' . get_the_title( $id ) . '</h1>' . $sum . '<p class="by">' . $by . '</p>' . $foot . '</div></section>';
}
function idc_render_front_cover() {
	return idc_lead() ? idc_cover( idc_lead(), true ) : '';
}
function idc_render_article_cover( $a, $c, $block ) {
	return idc_cover( id_pid( $block ), false );
}

/** The first paragraph of the essay, cut at a full sentence after about 400 characters. */
function idc_opening( $id ) {
	preg_match_all( '~<p\b[^>]*>(.*?)</p>~is', strip_shortcodes( get_post_field( 'post_content', $id ) ), $m );
	$para = '';
	foreach ( $m[1] as $p ) {
		$p = trim( preg_replace( '/\s+/u', ' ', html_entity_decode( wp_strip_all_tags( $p ), ENT_QUOTES | ENT_HTML5, 'UTF-8' ) ), " \xc2\xa0" );
		if ( mb_strlen( $p ) > 120 ) {
			$para = $p;
			break;
		}
	}
	// no break after an initial or a common short form
	$parts = preg_split( '~(?<=[.!?]|[.!?]["”’])(?<!\b[A-Z]\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<!\bRs\.)(?<!\bNo\.)\s+(?=[“"‘]?[A-Z])~u', $para );
	$out   = '';
	foreach ( (array) $parts as $s ) {
		$out .= ( $out ? ' ' : '' ) . $s;
		if ( mb_strlen( $out ) >= 340 ) {
			break;
		}
	}
	return $out;
}
function idc_render_begins() {
	$id   = idc_lead();
	$text = $id ? idc_opening( $id ) : '';
	return $text ? '<section class="band open rise"><h2>It begins</h2><p>' . esc_html( $text ) . '</p><a href="' . esc_url( get_permalink( $id ) ) . '"><span class="lines">Keep reading</span></a></section>' : '';
}

/** One essay as a small cover. */
function idc_card( $id ) {
	$art = idc_art( $id );
	$dye = idc_dyes()[ idc_dye( $id ) ];
	$pic = 'photo' === $art ? idc_photo( $id, 'id-480', '(min-width:760px) 356px, 74vw' ) : idc_canvas( $id, $dye[0] );
	list( , $name ) = idc_writer( $id );
	$cat = idc_subject( $id );
	return '<a href="' . esc_url( get_permalink( $id ) ) . '"><span class="face" style="--d:' . $dye[0] . '">' . $pic . '<span class="wm" aria-hidden="true"></span><h3>' . get_the_title( $id ) . '</h3></span><p>'
		. esc_html( $name ) . '<small>' . esc_html( ( $cat ? $cat->name . ', ' : '' ) . get_the_date( 'Y', $id ) ) . '</small></p></a>';
}
function idc_shelf( $ids, $heading ) {
	if ( ! $ids ) {
		return '';
	}
	_prime_post_caches( $ids );
	$li = '';
	foreach ( $ids as $id ) {
		$li .= '<li>' . idc_card( $id ) . '</li>';
	}
	return '<section class="shelfsec" aria-label="' . esc_attr( $heading ) . '"><div class="head"><h2>' . esc_html( $heading ) . '</h2><div class="arrows"><button type="button" aria-label="Previous covers" data-shelf="-1">←</button><button type="button" aria-label="Next covers" data-shelf="1">→</button></div></div>'
		. '<ul class="shelf" tabindex="0" aria-label="' . esc_attr( $heading ) . '">' . $li . '</ul></section>';
}
function idc_render_earlier() {
	return idc_shelf( get_posts( array( 'numberposts' => 12, 'fields' => 'ids', 'exclude' => array( idc_lead() ) ) ), 'Earlier covers' );
}
function idc_next_ids( $id, $n = 6 ) {
	$base = array( 'fields' => 'ids', 'numberposts' => $n, 'exclude' => array( $id ), 'date_query' => array( array( 'before' => get_post_field( 'post_date', $id ) ) ) );
	$tags = wp_get_post_tags( $id, array( 'fields' => 'ids' ) );
	$ids  = $tags ? get_posts( $base + array( 'tag__in' => $tags ) ) : array();
	$cat  = id_primary_category( $id );
	if ( count( $ids ) < $n && $cat ) {
		$ids = array_merge( $ids, get_posts( array_merge( $base, array( 'numberposts' => $n - count( $ids ), 'cat' => $cat->term_id, 'exclude' => array_merge( array( $id ), $ids ) ) ) ) );
	}
	if ( count( $ids ) < $n ) {
		$ids = array_merge( $ids, get_posts( array( 'fields' => 'ids', 'numberposts' => $n - count( $ids ), 'exclude' => array_merge( array( $id ), $ids ) ) ) );
	}
	return $ids;
}
// "Related" becomes "Read next". The readers' plugin adds the newsletter box in front of it (priority 10).
add_filter( 'render_block_id/related', function ( $html, $block, $instance = null ) {
	$id = (int) ( $instance->context['postId'] ?? get_the_ID() );
	return $id ? idc_shelf( idc_next_ids( $id ), 'Read next' ) : $html;
}, 5, 3 );

function idc_reply_to( $id ) {
	$ids = get_posts( array( 'numberposts' => 1, 'fields' => 'ids', 'meta_key' => 'id_reply_to', 'meta_value' => (string) $id ) );
	return $ids ? (int) $ids[0] : 0;
}
function idc_quote( $id ) {
	$s = trim( (string) get_post_meta( $id, 'id_sentence', true ), " \t\n\"“”" );
	return $s && idc_sentence_found( $s, get_post_field( 'post_content', $id ) ) ? $s : '';
}
function idc_ask_item( $label, $text, $url, $link, $title = '' ) {
	return '<li><p>' . esc_html( $label ) . '</p>' . ( '' !== $text ? '<p class="big">' . esc_html( $text ) . '</p>' : '' ) . '<a href="' . esc_url( $url ) . '"' . ( $title ? ' title="' . esc_attr( $title ) . '"' : '' ) . '><span class="lines">' . esc_html( $link ) . '</span></a></li>';
}
function idc_render_question() {
	$ids = get_posts( array( 'numberposts' => 1, 'fields' => 'ids', 'meta_key' => 'id_question', 'meta_compare' => '!=', 'meta_value' => '' ) );
	if ( ! $ids ) {
		return '';
	}
	$id    = (int) $ids[0];
	$reply = idc_reply_to( $id );
	$li    = '';
	foreach ( array_filter( array( $id, $reply ) ) as $p ) {
		$q   = idc_quote( $p );
		$li .= idc_ask_item( idc_writer( $p )[1], $q ? "“{$q}”" : idc_plain_title( $p ), get_permalink( $p ), $p === $id ? 'Read the essay' : 'Read the reply' );
	}
	$li .= idc_ask_item( 'The other side', 'Do you see it differently? Indus Dictum prints views it may not share.', home_url( '/write-for-us/' ), 'Propose a reply' );
	return '<section class="band ask"><h2>' . esc_html( get_post_meta( $id, 'id_question', true ) ) . '</h2><ol>' . $li . '</ol></section>';
}
function idc_render_disagree( $a, $c, $block ) {
	$id    = id_pid( $block );
	$li    = '';
	if ( comments_open( $id ) || get_comments_number( $id ) ) {
		$li .= idc_ask_item( 'Comment', 'Short thoughts, read by an editor before they appear.', '#comments', 'Open comments' );
	}
	$parent = (int) get_post_meta( $id, 'id_reply_to', true );
	$other  = $parent && 'publish' === get_post_status( $parent ) ? $parent : idc_reply_to( $id );
	if ( $other ) {
		$li .= idc_ask_item( $other === $parent ? 'This essay replies to' : 'A reply', idc_plain_title( $other ) . ': ' . idc_writer( $other )[1], get_permalink( $other ), 'Read the essay' );
	}
	$li .= idc_ask_item( 'Reply essay', 'Make the case against. If it is well argued, it gets its own cover.', home_url( '/write-for-us/' ), 'Propose a reply' );
	return '<section class="band ask" id="talk"><h2>Do you disagree?</h2><ol>' . $li . '</ol></section>';
}

function idc_face( $u, $size ) {
	$url  = get_user_meta( $u, 'id_picture', true );
	$name = get_the_author_meta( 'display_name', $u );
	return $url ? '<img src="' . esc_url( $url ) . '" alt="" width="' . $size . '" height="' . $size . '" loading="lazy">'
		: '<span class="initial" aria-hidden="true">' . esc_html( mb_strtoupper( mb_substr( $name, 0, 1 ) ) ) . '</span>';
}
function idc_render_writers() {
	$seen = array( id_staff_id() => true );
	$li   = '';
	$n    = 0;
	foreach ( get_posts( array( 'numberposts' => 300 ) ) as $p ) {
		$u = (int) $p->post_author;
		if ( isset( $seen[ $u ] ) ) {
			continue;
		}
		$seen[ $u ] = true;
		if ( ! get_user_meta( $u, 'id_picture', true ) ) {
			continue;
		}
		$role = get_user_meta( $u, 'id_role', true );
		$li  .= '<li><a href="' . esc_url( get_author_posts_url( $u ) ) . '">' . idc_face( $u, 116 ) . '<div><h3>' . esc_html( get_the_author_meta( 'display_name', $u ) ) . '</h3>' . ( $role ? '<small>' . esc_html( $role ) . '</small>' : '' ) . '</div></a></li>';
		if ( 6 === ++$n ) {
			break;
		}
	}
	return $li ? '<section class="band" id="writers"><h2>The writers</h2><ul class="who">' . $li . '</ul></section>' : '';
}
function idc_render_keep() {
	$form = shortcode_exists( 'id_form' ) ? preg_replace( '~<h2>.*?</h2>~', '', do_shortcode( '[id_form type="newsletter"]' ), 1 ) : '';
	$note = '';
	$or   = '<p>Reading is free for now.</p>';
	if ( idc_alerts_on() && idc_lead() ) {
		$or   = '<p>Or <button type="button" class="red" data-open="alerts"><span class="lines">get an alert on your phone</span></button> the moment it is published. Reading is free for now.</p>';
		$note = '<div class="note" aria-label="How an alert looks"><div><span class="mono"></span><small>Indus Dictum, now</small><b>' . esc_html( idc_writer( idc_lead() )[1] ) . '</b><span>' . esc_html( html_entity_decode( get_the_excerpt( idc_lead() ), ENT_QUOTES, 'UTF-8' ) ) . '</span></div></div>';
	}
	return '<section class="band keep' . ( $note ? '' : ' alone' ) . '"><div><h2>One essay a week, sent to you</h2>' . $form . $or . '</div>' . $note . '</section>';
}

function idc_render_article_tools( $a, $c, $block ) {
	$id = id_pid( $block );
	$u  = rawurlencode( get_permalink( $id ) );
	$t  = rawurlencode( idc_plain_title( $id ) );
	$cat = idc_subject( $id );
	$dye = idc_dyes()[ idc_dye( $id ) ];
	// what "Save" keeps, so the saved page can show the cover again
	$keep = array( 'i' => 'photo' === idc_art( $id ) ? (string) get_the_post_thumbnail_url( $id, 'id-480' ) : '', 'd' => $dye[0], 'f' => idc_dye( $id ), 'w' => idc_writer( $id )[1], 'm' => ( $cat ? $cat->name . ', ' : '' ) . get_the_date( 'Y', $id ) );
	if ( $keep['i'] ) {
		$keep['i'] = wp_make_link_relative( $keep['i'] );
	}
	return '<div class="tools" data-keep="' . esc_attr( wp_json_encode( $keep ) ) . '"><button type="button" data-act="listen" aria-pressed="false" hidden><span>Listen</span></button>'
		. '<button type="button" data-act="size">Text size</button><button type="button" data-act="save" aria-pressed="false"><span>Save</span></button>'
		. '<button type="button" data-act="share" aria-expanded="false">Share</button><a href="#talk">Comments</a>'
		. '<div class="shares" hidden><button type="button" data-act="copy">Copy link</button>'
		. '<a href="https://wa.me/?text=' . $t . '%20' . $u . '" rel="noopener">WhatsApp</a><a href="https://twitter.com/intent/tweet?text=' . $t . '&amp;url=' . $u . '" rel="noopener">X</a>'
		. '<a href="https://www.facebook.com/sharer/sharer.php?u=' . $u . '" rel="noopener">Facebook</a><a href="mailto:?subject=' . $t . '&amp;body=' . $u . '">Email</a><button type="button" data-act="print">Print</button></div></div>';
}

/** The key sentence, shown large about half way through. */
add_filter( 'the_content', function ( $html ) {
	if ( ! is_singular( 'post' ) || ! in_the_loop() || ! is_main_query() ) {
		return $html;
	}
	$id = get_the_ID();
	$q  = idc_quote( $id );
	// only after a paragraph that is followed by another top-level element
	if ( ! $q || ! preg_match_all( '~</p>(?=\s*<(?:p|h2|h3|figure|ul|ol)\b)~i', $html, $m, PREG_OFFSET_CAPTURE ) ) {
		return $html;
	}
	$at   = $m[0][ (int) floor( count( $m[0] ) / 2 ) ][1] + 4;
	$line = '“' . $q . '” ' . idc_writer( $id )[1] . ', Indus Dictum. ' . get_permalink( $id );
	$pull = '<aside class="pull" aria-label="Key sentence"><p class="big" aria-hidden="true">“' . esc_html( $q ) . '”</p><button type="button" data-say-share="' . esc_attr( $line ) . '"><span class="lines">Share this sentence</span></button></aside>';
	return substr( $html, 0, $at ) . $pull . substr( $html, $at );
}, 30 );

function idc_render_after( $a, $c, $block ) {
	$id  = id_pid( $block );
	$fix = get_post_meta( $id, 'id_correction', true );
	$out = $fix ? '<p class="id-note"><b>Correction:</b> ' . esc_html( $fix ) . '</p>' : '';
	$series = get_the_term_list( $id, 'series', '<p class="id-meta">Series: ', ', ', '</p>' );
	if ( $series && ! is_wp_error( $series ) ) {
		$out .= $series;
	}
	$out .= get_the_term_list( $id, 'post_tag', '<p class="id-chips">', ' ', '</p>' ) ?: '';
	$out .= '<p class="id-meta"><a class="id-lk" href="' . esc_url( home_url( '/contact/' ) ) . '">Report an error</a></p>';
	list( $u, $name ) = idc_writer( $id );
	if ( id_staff_id() !== $u ) {
		$bio  = get_the_author_meta( 'description', $u );
		$role = get_user_meta( $u, 'id_role', true );
		$out .= '<div class="bio">' . idc_face( $u, 150 ) . '<div><h2>' . esc_html( $name ) . '</h2><p>' . esc_html( $bio ? $bio : $role ) . '</p></div></div>';
	}
	$out .= '<div class="acts">' . ( idc_alerts_on() ? '<button type="button" data-follow="' . esc_attr( get_the_author_meta( 'user_nicename', $u ) ) . '"><span class="lines">Follow this writer</span></button>' : '' )
		. '<a href="' . esc_url( get_author_posts_url( $u ) ) . '"><span class="lines">All essays by ' . esc_html( $name ) . '</span></a></div>';
	return '<div class="after">' . $out . '</div>';
}
function idc_render_card( $a, $c, $block ) {
	return idc_card( id_pid( $block ) );
}
function idc_render_latest( $a ) {
	$li = '';
	foreach ( get_posts( array( 'numberposts' => max( 1, min( 60, (int) $a['count'] ) ), 'fields' => 'ids' ) ) as $id ) {
		$li .= '<li>' . idc_card( $id ) . '</li>';
	}
	return '<ul class="covers">' . $li . '</ul>';
}
function idc_render_foot() {
	$link = function ( $url, $text ) {
		return '<a href="' . esc_url( $url ) . '">' . $text . '</a>';
	};
	$nav = '';
	foreach ( array( '/about/' => 'About', '/write-for-us/' => 'Write for us', '/contact/' => 'Contact', '/copyright-notice/' => 'Copyright notice', '/privacy/' => 'Privacy', '/press/' => 'Press', '/archive/' => 'Archive by month', '/saved/' => 'Saved essays', '/feed/' => 'RSS' ) as $path => $text ) {
		$nav .= $link( home_url( $path ), $text );
	}
	$nav .= $link( 'https://www.facebook.com/IndusDictum', 'Facebook' ) . $link( 'https://twitter.com/IndusDictum', 'Twitter' ) . $link( 'https://www.linkedin.com/company/indusdictum', 'LinkedIn' ) . $link( 'https://dictumnews.com/', 'Dictum News' );
	return '<div class="foot"><a href="' . esc_url( home_url( '/' ) ) . '">' . idc_wordmark( '100%' ) . '</a><nav aria-label="Footer">' . $nav . '</nav><p>© 2017–' . esc_html( wp_date( 'Y' ) ) . ' Dictum Media, Inc.</p></div>' . idc_render_panels();
}

add_action( 'init', function () {
	$blocks = array(
		'masthead' => 'Header', 'foot' => 'Footer', 'front-cover' => 'This week’s cover', 'begins' => 'It begins', 'earlier' => 'Earlier covers',
		'question' => 'The question', 'writers' => 'The writers', 'keep' => 'One essay a week', 'article-cover' => 'Essay cover',
		'article-tools' => 'Essay tools', 'after' => 'After the essay', 'disagree' => 'Do you disagree?', 'card' => 'Cover card', 'latest' => 'Latest covers',
	);
	wp_register_script( 'idc-editor', get_theme_file_uri( 'assets/cover-editor.js' ), array( 'wp-blocks', 'wp-element', 'wp-server-side-render' ), wp_get_theme()->get( 'Version' ), true );
	wp_localize_script( 'idc-editor', 'idcBlocks', $blocks );
	foreach ( $blocks as $name => $title ) {
		register_block_type( "idc/$name", array(
			'api_version'           => 3,
			'title'                 => $title,
			'category'              => 'theme',
			'attributes'            => 'latest' === $name ? array( 'count' => array( 'type' => 'number', 'default' => 20 ) ) : array(),
			'uses_context'          => array( 'postId' ),
			'editor_script_handles' => array( 'idc-editor' ),
			'render_callback'       => 'idc_render_' . str_replace( '-', '_', $name ),
		) );
	}
} );

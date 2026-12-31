<?php
/** The new essay fields, added to the parent's "Indus Dictum" box, and the writer's role. */
defined( 'ABSPATH' ) || exit;

function idc_fields() {
	return array( 'id_dye', 'id_art', 'id_sentence', 'id_question', 'id_reply_to', 'id_no_alert' );
}
/** Text as a reader sees it, so a copied sentence matches whatever the quotes and spaces look like. */
function idc_flat( $s ) {
	$s = html_entity_decode( wp_strip_all_tags( (string) $s ), ENT_QUOTES | ENT_HTML5, 'UTF-8' );
	$s = strtr( $s, array( '“' => '"', '”' => '"', '‘' => "'", '’' => "'", "\xc2\xa0" => ' ' ) );
	return trim( preg_replace( '/\s+/u', ' ', $s ) );
}
function idc_sentence_found( $sentence, $content ) {
	$s = trim( idc_flat( $sentence ), ' "' );
	return '' !== $s && false !== mb_strpos( idc_flat( $content ), $s );
}
function idc_box( $post ) {
	$get = function ( $k ) use ( $post ) {
		return (string) get_post_meta( $post->ID, $k, true );
	};
	$label = function ( $for, $text ) {
		return '<p><label style="display:block;font-weight:600" for="' . $for . '">' . $text . '</label>';
	};
	$select = function ( $k, $opts ) use ( $get ) {
		$o = '';
		foreach ( $opts as $v => $t ) {
			$o .= '<option value="' . esc_attr( $v ) . '"' . selected( $get( $k ), (string) $v, false ) . '>' . esc_html( $t ) . '</option>';
		}
		return '<select id="' . $k . '" name="' . $k . '" style="max-width:100%">' . $o . '</select></p>';
	};
	$dyes = array( '' => 'By subject' );
	foreach ( array_keys( idc_dyes() ) as $d ) {
		$dyes[ $d ] = ucfirst( $d );
	}
	$essays = array( '' => 'Not a reply' );
	foreach ( get_posts( array( 'numberposts' => 500, 'exclude' => array( $post->ID ) ) ) as $p ) {
		$essays[ $p->ID ] = idc_plain_title( $p->ID );
	}
	echo '<hr>' . $label( 'id_dye', 'Cover colour' ) . $select( 'id_dye', $dyes );
	echo $label( 'id_art', 'Cover' ) . $select( 'id_art', array( '' => 'My picture', 'drawn' => 'Drawn by the site', 'special' => 'A special drawing' ) );
	$warn = $get( 'id_sentence' ) && ! idc_sentence_found( $get( 'id_sentence' ), $post->post_content );
	echo $label( 'id_sentence', 'Key sentence (copied word for word from the essay)' ) . '<textarea id="id_sentence" name="id_sentence" rows="2" style="width:100%">' . esc_textarea( $get( 'id_sentence' ) ) . '</textarea></p>';
	echo '<p id="idc-warn" role="alert" style="color:#b32d2e;font-weight:600"' . ( $warn ? '' : ' hidden' ) . '>This sentence is not in the essay word for word, so it will not be shown.</p>';
	echo $label( 'id_question', 'The question this essay argues' ) . '<input type="text" id="id_question" name="id_question" style="width:100%" value="' . esc_attr( $get( 'id_question' ) ) . '"></p>';
	echo $label( 'id_reply_to', 'This essay replies to' ) . $select( 'id_reply_to', $essays );
	echo '<p><label><input type="checkbox" name="id_no_alert" value="1"' . checked( $get( 'id_no_alert' ), '1', false ) . '> No alert for this essay</label></p>';
	?>
<script>
(function(){
	var box=document.getElementById('id_sentence'),warn=document.getElementById('idc-warn');
	function flat(s){var d=document.createElement('div');d.innerHTML=s.replace(/<!--[\s\S]*?-->/g,'').replace(/<\/(p|h\d|li)>/g,' ');return d.textContent.replace(/[“”]/g,'"').replace(/[‘’]/g,"'").replace(/\s+/g,' ').trim()}
	box.addEventListener('input',function(){
		var ed=window.wp&&wp.data&&wp.data.select('core/editor');if(!ed)return;
		var s=flat(box.value).replace(/^["\s]+|["\s]+$/g,'');
		warn.hidden=!s||flat(ed.getEditedPostContent()).indexOf(s)>-1;
	});
})();
</script>
	<?php
}
// Same box as the parent's: draw its fields, then ours.
add_action( 'add_meta_boxes_post', function () {
	global $wp_meta_boxes;
	$old = $wp_meta_boxes['post']['normal']['high']['id_fields']['callback'] ?? null;
	add_meta_box( 'id_fields', 'Indus Dictum', function ( $post ) use ( $old ) {
		if ( $old ) {
			$old( $post );
		}
		idc_box( $post );
	}, 'post', 'normal', 'high' );
}, 20 );
add_action( 'save_post_post', function ( $post_id ) {
	if ( ! isset( $_POST['id_fields_nonce'] ) || ! wp_verify_nonce( sanitize_key( $_POST['id_fields_nonce'] ), 'id_fields' )
		|| ! current_user_can( 'edit_post', $post_id ) || wp_is_post_revision( $post_id ) ) {
		return;
	}
	foreach ( idc_fields() as $k ) {
		$v = isset( $_POST[ $k ] ) ? sanitize_textarea_field( wp_unslash( $_POST[ $k ] ) ) : '';
		if ( '' === $v ) {
			delete_post_meta( $post_id, $k );
		} else {
			update_post_meta( $post_id, $k, $v );
		}
	}
} );

function idc_user_field( $user ) {
	echo '<table class="form-table"><tr><th><label for="id_role">Writer role</label></th><td><input type="text" class="regular-text" name="id_role" id="id_role" value="' . esc_attr( get_user_meta( $user->ID, 'id_role', true ) ) . '"><p class="description">For example: Retired IAS officer</p></td></tr></table>';
}
add_action( 'show_user_profile', 'idc_user_field' );
add_action( 'edit_user_profile', 'idc_user_field' );
function idc_user_save( $user_id ) {
	if ( current_user_can( 'edit_user', $user_id ) && isset( $_POST['id_role'] ) ) {
		check_admin_referer( 'update-user_' . $user_id );
		update_user_meta( $user_id, 'id_role', sanitize_text_field( wp_unslash( $_POST['id_role'] ) ) );
	}
}
add_action( 'personal_options_update', 'idc_user_save' );
add_action( 'edit_user_profile_update', 'idc_user_save' );

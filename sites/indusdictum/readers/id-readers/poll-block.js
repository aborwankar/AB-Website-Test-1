/* ID Readers - By Claude: the Poll block in the editor. */
(function (wp) {
'use strict';
var el = wp.element.createElement, C = wp.components;
var newId = function () { return Math.random().toString(36).slice(2, 10) + Date.now().toString(36); };
wp.blocks.registerBlockType('id-readers/poll', {
	title: 'Poll',
	icon: 'chart-bar',
	category: 'widgets',
	edit: function (props) {
		var a = props.attributes, set = props.setAttributes;
		// a new block, or a copy of one already on the page, gets its own number
		wp.element.useEffect(function () {
			var first = null;
			(function walk(rows) {
				rows.forEach(function (b) {
					if (!first && a.pid && b.name === 'id-readers/poll' && b.attributes.pid === a.pid) first = b.clientId;
					walk(b.innerBlocks);
				});
			})(wp.data.select('core/block-editor').getBlocks());
			if (!a.pid || (first && first !== props.clientId)) set({ pid: newId() });
		}, []);
		function answer(i, v) { var next = a.answers.slice(); next[i] = v; set({ answers: next }); }
		return el('div', wp.blockEditor.useBlockProps({ style: { borderTop: '2px solid', borderBottom: '2px solid', padding: '12px 0' } }),
			el(C.TextControl, { label: 'Poll question', value: a.question, onChange: function (v) { set({ question: v }); } }),
			a.answers.map(function (v, i) {
				return el('div', { key: i, style: { display: 'flex', gap: '8px', alignItems: 'flex-end' } },
					el('div', { style: { flex: 1 } }, el(C.TextControl, { label: 'Answer ' + (i + 1), value: v, onChange: function (t) { answer(i, t); } })),
					a.answers.length > 2 ? el(C.Button, { variant: 'tertiary', onClick: function () { set({ answers: a.answers.filter(function (x, j) { return j !== i; }) }); } }, 'Remove') : null);
			}),
			a.answers.length < 6 ? el(C.Button, { variant: 'secondary', onClick: function () { set({ answers: a.answers.concat('') }); } }, 'Add answer') : null,
			el(C.TextControl, { label: 'Last day of voting (optional)', type: 'date', value: a.closes, onChange: function (v) { set({ closes: v }); } }),
			el('p', { style: { fontSize: '12px' } }, 'Once votes are in, don’t change or reorder the answers: add a new Poll block instead.'));
	},
	save: function () { return null; }
});
})(window.wp);

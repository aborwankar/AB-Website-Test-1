(function (wp) {
	var el = wp.element.createElement, be = wp.blockEditor, c = wp.components, SSR = wp.serverSideRender;
	var names = ['masthead', 'breaking', 'copyright', 'stories', 'kicker', 'byline', 'lead-picture', 'tools', 'old-note', 'key-points', 'after-article', 'comments', 'related', 'subsections', 'writer-head', 'search-form', 'saved', 'updated'];
	var sources = ['lead', 'picks', 'latest', 'category', 'opinion', 'cartoons', 'discussed', 'read', 'live'];
	names.forEach(function (n) {
		wp.blocks.registerBlockType('id/' + n, {
			edit: function (p) {
				var a = p.attributes, set = p.setAttributes;
				var text = function (label, key, type) {
					return el(c.TextControl, { label: label, type: type || 'text', value: a[key], onChange: function (v) { var o = {}; o[key] = type === 'number' ? Number(v) : v; set(o); } });
				};
				return el('div', be.useBlockProps(),
					n === 'stories' && el(be.InspectorControls, null, el(c.PanelBody, { title: 'Story list' },
						el(c.SelectControl, { label: 'Which stories', value: a.source, options: sources.map(function (s) { return { label: s, value: s }; }), onChange: function (v) { set({ source: v }); } }),
						text('Section (its short name, e.g. health)', 'category'), text('Heading', 'heading'), text('How many', 'count', 'number'))),
					el(SSR, { block: 'id/' + n, attributes: a, EmptyResponsePlaceholder: function () { return el('p', null, wp.blocks.getBlockType('id/' + n).title + ' (shows when it has something to show)'); } }));
			},
			save: function () { return null; }
		});
	});
	wp.blocks.registerBlockType('id/entry', {
		edit: function (p) {
			return el('div', be.useBlockProps({ style: { borderLeft: '3px solid #c4124a', paddingLeft: 12 } }),
				el(c.TextControl, { label: 'Time of this entry (IST)', type: 'datetime-local', value: p.attributes.time, onChange: function (v) { p.setAttributes({ time: v }); } }),
				el(be.InnerBlocks, { template: [['core/heading', { level: 3, placeholder: 'Entry headline' }], ['core/paragraph', {}]] }));
		},
		save: function () { return el(be.InnerBlocks.Content); }
	});
})(window.wp);

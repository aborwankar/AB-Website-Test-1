// Shows the Cover's server-drawn blocks in the Site Editor.
Object.keys(window.idcBlocks || {}).forEach(function (n) {
	wp.blocks.registerBlockType('idc/' + n, {
		title: window.idcBlocks[n], category: 'theme',
		edit: function (p) { return wp.element.createElement(wp.serverSideRender, { block: 'idc/' + n, attributes: p.attributes }); },
		save: function () { return null; }
	});
});

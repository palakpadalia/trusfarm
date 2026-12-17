// Owner dashboard: see public/js/trusfarm_board.js and trusfarm_demo/dashboards.py
frappe.pages["trusfarm-owner"].on_page_load = function (wrapper) {
	frappe.require("/assets/trusfarm_demo/js/trusfarm_board.js", () => {
		frappe.pages["trusfarm-owner"].board = trusfarm.make_board(wrapper, "owner", "Owner");
	});
};

frappe.pages["trusfarm-owner"].on_page_show = function () {
	frappe.pages["trusfarm-owner"].board && frappe.pages["trusfarm-owner"].board.refresh();
};

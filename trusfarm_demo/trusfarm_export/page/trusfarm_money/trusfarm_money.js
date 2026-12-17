// Money dashboard: see public/js/trusfarm_board.js and trusfarm_demo/dashboards.py
frappe.pages["trusfarm-money"].on_page_load = function (wrapper) {
	frappe.require("/assets/trusfarm_demo/js/trusfarm_board.js", () => {
		frappe.pages["trusfarm-money"].board = trusfarm.make_board(wrapper, "money", "Money");
	});
};

frappe.pages["trusfarm-money"].on_page_show = function () {
	frappe.pages["trusfarm-money"].board && frappe.pages["trusfarm-money"].board.refresh();
};

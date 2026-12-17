// Sales and Sourcing dashboard: see public/js/trusfarm_board.js and trusfarm_demo/dashboards.py
frappe.pages["trusfarm-sales"].on_page_load = function (wrapper) {
	frappe.require("/assets/trusfarm_demo/js/trusfarm_board.js", () => {
		frappe.pages["trusfarm-sales"].board = trusfarm.make_board(wrapper, "sales", "Sales and Sourcing");
	});
};

frappe.pages["trusfarm-sales"].on_page_show = function () {
	frappe.pages["trusfarm-sales"].board && frappe.pages["trusfarm-sales"].board.refresh();
};

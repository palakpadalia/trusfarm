// Documents and Shipments dashboard: see public/js/trusfarm_board.js and trusfarm_demo/dashboards.py
frappe.pages["trusfarm-shipments"].on_page_load = function (wrapper) {
	frappe.require("/assets/trusfarm_demo/js/trusfarm_board.js", () => {
		frappe.pages["trusfarm-shipments"].board = trusfarm.make_board(wrapper, "shipments", "Documents and Shipments");
	});
};

frappe.pages["trusfarm-shipments"].on_page_show = function () {
	frappe.pages["trusfarm-shipments"].board && frappe.pages["trusfarm-shipments"].board.refresh();
};

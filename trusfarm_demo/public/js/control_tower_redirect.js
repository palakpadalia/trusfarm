// The Exim app's Control Tower page (/app/control-tower) shows fixed sample figures from its own
// code. TrusFarm uses the live Control Tower built from real documents, so opening the old page
// (from the Exim workspace shortcut, a bookmark or search) goes straight to the live one.
// Added through the page_js hook; the exim files are not changed.
frappe.pages["control-tower"].on_page_load = function () {
	frappe.set_route("trusfarm-control-tower");
};
frappe.pages["control-tower"].on_page_show = function () {
	frappe.set_route("trusfarm-control-tower");
};

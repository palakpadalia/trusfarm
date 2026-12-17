frappe.query_reports["Documents Due"] = {
	filters: [
		{ fieldname: "responsible_party", label: __("Responsible Party"), fieldtype: "Select",
		  options: ["", "TrusFarm", "Supplier", "Test Lab", "Fumigation Agency", "CHA", "Forwarder", "Insurer", "Bank"] },
		{ fieldname: "export_shipment", label: __("Shipment"), fieldtype: "Link", options: "Export Shipment" },
		{ fieldname: "only_late", label: __("Only Late"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (data && (column.fieldname === "days_late" || column.fieldname === "document_type") && data.is_late) {
			return `<span class="indicator-pill red">${frappe.utils.escape_html(String(value))}</span>`;
		}
		return default_formatter(value, row, column, data);
	},
};

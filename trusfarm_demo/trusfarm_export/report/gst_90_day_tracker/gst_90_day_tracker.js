frappe.query_reports["GST 90-Day Tracker"] = {
	filters: [
		{ fieldname: "supplier", label: __("Supplier"), fieldtype: "Link", options: "Supplier" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Exported", "Exported Late", "Not Exported"] },
		{ fieldname: "only_attention", label: __("Only Amber and Red"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (data && column.fieldname === "status" && value) {
			return `<span class="indicator-pill ${data.color}">${frappe.utils.escape_html(value)}</span>`;
		}
		return default_formatter(value, row, column, data);
	},
};

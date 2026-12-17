// Order Status: coloured Documents / Goods / Money columns. The words always show; colour only adds to them.
frappe.query_reports["Order Status"] = {
	filters: [
		{ fieldname: "customer", label: __("Buyer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "documents", label: __("Documents"), fieldtype: "Select", options: ["", "Not Started", "Pending", "Partly Received", "Complete", "Sent to Buyer"] },
		{ fieldname: "goods", label: __("Goods"), fieldtype: "Select", options: ["", "Awaiting Goods", "Received", "Planning", "Loading", "Shipped", "Arrived", "Delivered"] },
		{ fieldname: "money", label: __("Money"), fieldtype: "Select", options: ["", "Advance Due", "Advance Received", "Balance Due", "Overdue", "Paid", "BRC Closed"] },
		{ fieldname: "only_late", label: __("Only Late"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		const coloured = { documents: "documents_color", goods: "goods_color", money: "money_color" };
		if (data && coloured[column.fieldname] && value) {
			return `<span class="indicator-pill ${data[coloured[column.fieldname]]}">${frappe.utils.escape_html(value)}</span>`;
		}
		return default_formatter(value, row, column, data);
	},
};

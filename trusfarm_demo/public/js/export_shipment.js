// Document tracker on Export Shipment: summary line at the top, and buttons that mark the
// rows selected in the Required Documents table. Status and counts are worked out on the
// server (trusfarm_demo.document_tracker) when the shipment is saved.

frappe.ui.form.on("Export Shipment", {
	refresh(frm) {
		trusfarm_show_document_summary(frm);
		if (frm.is_new()) return;
		const group = __("Documents");
		frm.add_custom_button(__("Mark Received"), () => trusfarm_mark_documents(frm, "Final Received"), group);
		frm.add_custom_button(__("Mark Checked"), () => trusfarm_mark_documents(frm, "Checked"), group);
		frm.add_custom_button(__("Mark Sent to Buyer"), () => trusfarm_mark_documents(frm, "Sent to Buyer"), group);
	},
});

function trusfarm_show_document_summary(frm) {
	if (!frm.doc.document_summary) return;
	const late = frm.doc.documents_late || 0;
	const color = late ? "red" : frm.doc.documents_pending ? "orange" : "green";
	frm.dashboard.set_headline_alert(
		`<div class="indicator ${color}">${__("Documents")}: ${frappe.utils.escape_html(frm.doc.document_summary)}</div>`
	);
}

function trusfarm_mark_documents(frm, status) {
	const rows = frm.fields_dict.required_documents.grid.get_selected_children();
	if (!rows.length) {
		frappe.msgprint(__("Select the rows in the Required Documents table first."));
		return;
	}
	const today = frappe.datetime.get_today();
	rows.forEach((row) => {
		frappe.model.set_value(row.doctype, row.name, "tracker_status", status);
		// a checked or received document has been received; sending it to the buyer also dates it
		if (!row.received_on) frappe.model.set_value(row.doctype, row.name, "received_on", today);
		if (status === "Sent to Buyer" && !row.sent_on) frappe.model.set_value(row.doctype, row.name, "sent_on", today);
	});
	frm.save();
}

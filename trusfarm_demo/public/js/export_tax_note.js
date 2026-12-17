// Export under LUT: the Taxes table is empty on purpose (India Compliance clears GST for overseas
// buyers when "Is Export With GST" is off). Say so at the top of the form.
(function () {
	if (window.trusfarm_export_tax_note) return; // loaded once for all four forms
	window.trusfarm_export_tax_note = true;
	const show = (frm) => {
		if (frm.is_new()) return;
		frappe.call({
			method: "trusfarm_demo.export_tax.export_tax_note",
			args: { doctype: frm.doctype, name: frm.doc.name },
			callback: (r) => {
				if (!r.message) return;
				frm.dashboard.add_comment(
					`<b>${__("No GST on this export")}</b>: ${frappe.utils.escape_html(r.message)} ${__("The empty Taxes table is correct.")}`,
					"green",
					true
				);
			},
		});
	};
	["Quotation", "Sales Order", "Sales Invoice", "Payment Entry"].forEach((dt) => frappe.ui.form.on(dt, { refresh: show }));
})();

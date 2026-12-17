// BRC Management: after exim's own lookup (which fills the invoice's total of all payments),
// put back the amount this row's Payment Entry allocated. The save does the same on the server
// (trusfarm_demo.brc_fix), so the figures stay right either way.

frappe.ui.form.on("BRC Payment", {
	voucher_no(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.voucher_no || !frm.doc.invoice_no) return;
		// wait for exim's request on this event to finish, then correct its result
		frappe.after_ajax(() =>
			frappe
				.xcall("trusfarm_demo.brc_fix.payment_allocation", {
					invoice: frm.doc.invoice_no,
					voucher_type: row.voucher_type,
					voucher_no: row.voucher_no,
				})
				.then((amounts) => {
					if (!amounts) return;
					frappe.model.set_value(cdt, cdn, "paid_amount", amounts.paid_amount);
					frappe.model.set_value(cdt, cdn, "total_allocated_amount", amounts.total_allocated_amount);
				})
		);
	},
});

// Export Costing: figures refresh as inputs change (server-side calculate, the same one the
// save uses), and "Create Quotation" opens a USD Quotation with only item, qty and price.

const EXPORT_COSTING_INPUTS = [
	"qty",
	"supplier_rate",
	"transport_charges",
	"cha_port_charges",
	"freight_usd",
	"insurance_usd",
	"exchange_rate",
	"selling_rate_usd",
	"rodtep_percent",
	"target_margin_percent",
];

frappe.ui.form.on("Export Costing", {
	setup(frm) {
		frm.set_query("supplier_quotation", () => ({ filters: { docstatus: 1 } }));
	},

	refresh(frm) {
		if (!frm.is_new() && !frm.doc.quotation && frm.doc.selling_rate_usd) {
			frm.add_custom_button(__("Create Quotation"), () =>
				frappe.model.open_mapped_doc({
					method: "trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing.make_quotation",
					frm,
				})
			);
		}
	},
});

EXPORT_COSTING_INPUTS.forEach((field) => {
	frappe.ui.form.on("Export Costing", field, (frm) => export_costing_recalculate(frm));
});

const export_costing_recalculate = frappe.utils.debounce((frm) => {
	frappe
		.xcall("trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing.get_calculation", {
			values: frm.doc,
		})
		.then((figures) => {
			Object.entries(figures).forEach(([field, value]) => {
				if (frm.doc[field] !== value) frm.doc[field] = value;
			});
			frm.refresh_fields();
		});
}, 300);

// Opportunity: "Create Export Costing" from a submitted Supplier Quotation.

frappe.ui.form.on("Opportunity", {
	refresh(frm) {
		if (frm.is_new() || !frappe.model.can_create("Export Costing")) return;
		frm.add_custom_button(__("Create Export Costing"), () => trusfarm_create_export_costing(frm));
	},
});

function trusfarm_create_export_costing(frm) {
	const items = (frm.doc.items || []).map((row) => row.item_code).filter(Boolean);
	const dialog = new frappe.ui.Dialog({
		title: __("Create Export Costing"),
		fields: [
			{
				fieldname: "item_code",
				fieldtype: "Link",
				label: __("Item"),
				options: "Item",
				reqd: 1,
				default: items[0],
				get_query: () => (items.length ? { filters: { name: ["in", items] } } : {}),
			},
			{
				fieldname: "supplier_quotation",
				fieldtype: "Link",
				label: __("Supplier Quotation (submitted)"),
				options: "Supplier Quotation",
				reqd: 1,
				get_query: () => ({
					query: "trusfarm_demo.export_costing_queries.supplier_quotations_for_item",
					filters: { item_code: dialog.get_value("item_code") },
				}),
			},
		],
		primary_action_label: __("Create"),
		primary_action(values) {
			frappe
				.xcall("trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing.make_from_opportunity", {
					opportunity: frm.doc.name,
					supplier_quotation: values.supplier_quotation,
					item_code: values.item_code,
				})
				.then((doc) => {
					dialog.hide();
					frappe.model.sync(doc);
					frappe.set_route("Form", doc.doctype, doc.name);
				});
		},
	});
	dialog.show();
}

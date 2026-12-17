"""Step 4: the export and purchase print formats (A4, one shared style in templates/print/export_macros.html).

Run: bench --site trusfarm.local execute trusfarm_demo.setup.print_formats.run

Safe to run twice. They are standard print formats of the TrusFarm Export module, so with
developer_mode on Frappe also writes them into the app as files; a fresh install loads them
from there. Each format only includes its template from templates/print/.
"""

import frappe

FORMATS = [
	("Export Proforma Invoice", "Quotation", "proforma_invoice.html"),
	("Export Proforma Invoice - Sales Order", "Sales Order", "proforma_invoice.html"),
	("Export Commercial Invoice", "Sales Invoice", "commercial_invoice.html"),
	("Export Packing List", "Sales Invoice", "packing_list.html"),
	("TrusFarm Request for Quotation", "Request for Quotation", "request_for_quotation.html"),
	("TrusFarm Purchase Order", "Purchase Order", "purchase_order.html"),
	("TrusFarm Goods Receipt Note", "Purchase Receipt", "goods_receipt_note.html"),
	("TrusFarm Purchase Invoice", "Purchase Invoice", "purchase_invoice.html"),
]


def run():
	for name, doctype, template in FORMATS:
		values = {
			"doc_type": doctype,
			"module": "TrusFarm Export",
			"standard": "Yes",
			"custom_format": 1,
			"print_format_type": "Jinja",
			"print_format_builder": 0,
			"disabled": 0,
			"html": f'{{% include "trusfarm_demo/templates/print/{template}" %}}',
		}
		meta = frappe.get_meta("Print Format")
		# each Print Format picks its own PDF engine; this bench has Chrome, not wkhtmltopdf
		for field, value in (("pdf_generator", "chrome"), ("margin_top", 12), ("margin_bottom", 16), ("margin_left", 12), ("margin_right", 12), ("page_number", "Hide")):
			if meta.has_field(field):
				values[field] = value
		if frappe.db.exists("Print Format", name):
			doc = frappe.get_doc("Print Format", name)
			doc.update(values)
			doc.save()
		else:
			frappe.get_doc({"doctype": "Print Format", "name": name, **values}).insert()
		print(f"{name} ({doctype})")
	frappe.db.commit()

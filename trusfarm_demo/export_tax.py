"""Why an export document has no tax rows.

India Compliance clears GST taxes on sales documents and payments for overseas buyers when
"Is Export With GST" is off (export under LUT, zero-rated). The empty Taxes table is correct;
this note says so on the form, with the LUT in force.
"""

import frappe

from trusfarm_demo.print_utils import lut_statement

DOCTYPES = ("Quotation", "Sales Order", "Sales Invoice", "Payment Entry")


@frappe.whitelist()
def export_tax_note(doctype, name):
	if doctype not in DOCTYPES:
		return None
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	if doctype == "Payment Entry":
		if doc.party_type != "Customer" or not doc.party:
			return None
		probe = frappe._dict(gst_category=frappe.db.get_value("Customer", doc.party, "gst_category"), is_export_with_gst=0)
		date = doc.posting_date
	else:
		probe = doc
		date = doc.get("posting_date") or doc.get("transaction_date")
	if probe.get("is_export_with_gst") or (probe.get("gst_category") or "") not in ("Overseas", "SEZ"):
		return None
	lut = lut_statement(probe, date)
	return lut or "Export without payment of IGST (zero-rated). No LUT found for this date."

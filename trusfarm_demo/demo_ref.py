"""Demo Ref: a read-only tag on demo transactions, so they can be found and removed safely.

A demo script sets `frappe.flags.demo_ref` (for example "TF-01"); every document inserted while
it is set gets that tag, including documents other apps create along the way (exim's RoDTEP
Journal Entry and BRC record). Nothing is tagged when the flag is not set.
"""

import frappe

DEMO_REF_DOCTYPES = [
	"Lead", "Opportunity", "Request for Quotation", "Supplier Quotation", "Export Costing", "Quotation",
	"Sales Order", "Payment Entry", "Material Request", "Purchase Order", "Purchase Receipt",
	"Quality Inspection", "Purchase Invoice", "Batch", "Stock Entry", "Export Shipment",
	"Container Loading Sheet", "Delivery Note", "Sales Invoice", "Journal Entry", "BRC Management",
	"Rodtep Claim", "Duty DrawBack Claim", "IGST Refund Claim", "ToDo", "Event",
]


def tag(doc, method=None):
	ref = frappe.flags.get("demo_ref")
	if ref and doc.doctype in DEMO_REF_DOCTYPES and doc.meta.has_field("demo_ref") and not doc.get("demo_ref"):
		doc.demo_ref = ref


def records(ref):
	"""Every document carrying this Demo Ref, by doctype."""
	out = {}
	for doctype in DEMO_REF_DOCTYPES:
		if frappe.get_meta(doctype).has_field("demo_ref"):
			names = frappe.get_all(doctype, filters={"demo_ref": ref}, pluck="name")
			if names:
				out[doctype] = names
	return out

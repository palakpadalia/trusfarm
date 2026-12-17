"""Step 3: document types and the "Agri Export Set" document template.

Run: bench --site trusfarm.local execute trusfarm_demo.setup.documents.run

Safe to run twice. The rules are SAMPLES to confirm with a CHA. Each template row says who
sends the document, when it is due, and when it applies (incoterm, item group).
"""

import frappe

from trusfarm_demo.setup import customizations
from trusfarm_demo.setup.masters import upsert

TEMPLATE = "Agri Export Set"

# document, responsible party, due based on, offset days, mandatory, only incoterms, only item groups, not item groups
RULES = [
	("Proforma Invoice", "TrusFarm", "Order Date", 0, 1, "", "", ""),
	("Lab Test Report", "Test Lab", "Loading Date", -5, 1, "", "", ""),
	("Aflatoxin Certificate", "Test Lab", "Loading Date", -5, 1, "", "Peanuts", ""),
	("Phytosanitary Certificate", "CHA", "ETD", -1, 1, "", "", "Guar Gum"),
	("Fumigation Certificate", "Fumigation Agency", "ETD", -1, 1, "", "", "Guar Gum"),
	("Commercial Invoice", "TrusFarm", "Loading Date", -2, 1, "", "", ""),
	("Packing List", "TrusFarm", "Loading Date", -2, 1, "", "", ""),
	("Shipping Instructions", "TrusFarm", "Loading Date", -3, 1, "", "", ""),
	("VGM Declaration", "TrusFarm", "Loading Date", 0, 1, "", "", ""),
	("Shipping Bill", "CHA", "Loading Date", 1, 1, "", "", ""),
	("Draft BL", "Forwarder", "Loading Date", 2, 1, "", "", ""),
	("Final BL", "Forwarder", "ETD", 5, 1, "", "", ""),
	("Certificate of Origin", "CHA", "ETD", 7, 1, "", "", ""),
	("Insurance Certificate", "Insurer", "ETD", -1, 1, "CIF", "", ""),
	("Payment Advice / eBRC", "Bank", "After Payment", 0, 0, "", "", ""),
]


def run():
	customizations.apply()
	for row in RULES:
		upsert("Document Type", {"document_name": row[0], "is_active": 1}, name=row[0])

	items = [
		{
			"document_type": doc,
			"responsible_party": party,
			"due_basis": basis,
			"due_offset_days": offset,
			"is_mandatory": mandatory,
			"only_for_incoterms": incoterms,
			"only_for_item_groups": only_groups,
			"not_for_item_groups": not_groups,
		}
		for doc, party, basis, offset, mandatory, incoterms, only_groups, not_groups in RULES
	]
	description = "Sample document rules for agri exports. Confirm with a CHA before real use."
	if frappe.db.exists("Document Template", TEMPLATE):
		template = frappe.get_doc("Document Template", TEMPLATE)
		template.update({"description": description, "is_active": 1, "submission_blocking_level": "None"})
		# rows are rebuilt from RULES so the template always matches this file
		template.set("required_documents", items)
		template.save()
	else:
		frappe.get_doc(
			{
				"doctype": "Document Template",
				"template_name": TEMPLATE,
				"description": description,
				"is_active": 1,
				"submission_blocking_level": "None",
				"required_documents": items,
			}
		).insert()
	frappe.db.commit()
	print(f"{len(RULES)} document types and template {TEMPLATE} ready")

"""Custom fields and property setters owned by trusfarm_demo.

Kept as code, not database-only records, so a fresh install recreates them: `apply` runs
after install and after every migrate, and is safe to run any number of times."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

MODULE = "TrusFarm Export"

RESPONSIBLE_PARTIES = "TrusFarm\nSupplier\nTest Lab\nFumigation Agency\nCHA\nForwarder\nInsurer\nBank"
TRACKER_STATUSES = "Pending\nDraft Received\nChecked\nFinal Received\nSent to Buyer"
DOCUMENT_STATUSES = "Pending\nPartly Received\nComplete\nSent to Buyer"
DUE_BASES = "Order Date\nLoading Date\nETD\nAfter Payment"


def _hidden(fieldname, fieldtype, insert_after, label):
	# what the template set on a row, kept to tell template values from a user's edits
	return {"fieldname": fieldname, "label": label, "fieldtype": fieldtype, "insert_after": insert_after, "hidden": 1, "read_only": 1, "no_copy": 1, "module": MODULE}


DOCUMENT_TRACKER_FIELDS = {
	"Required Document": [
		{"fieldname": "tracker_status", "label": "Tracker Status", "fieldtype": "Select", "options": TRACKER_STATUSES, "default": "Pending", "insert_after": "document_type", "in_list_view": 1, "columns": 2, "module": MODULE},
		{"fieldname": "responsible_party", "label": "Responsible Party", "fieldtype": "Select", "options": "\n" + RESPONSIBLE_PARTIES, "insert_after": "tracker_status", "in_list_view": 1, "columns": 2, "module": MODULE},
		{"fieldname": "responsible_person", "label": "Responsible Person", "fieldtype": "Link", "options": "User", "insert_after": "responsible_party", "module": MODULE},
		{"fieldname": "due_date", "label": "Due Date", "fieldtype": "Date", "insert_after": "responsible_person", "in_list_view": 1, "columns": 1, "module": MODULE},
		{"fieldname": "received_on", "label": "Received On", "fieldtype": "Date", "insert_after": "due_date", "in_list_view": 1, "columns": 1, "module": MODULE},
		{"fieldname": "sent_on", "label": "Sent On", "fieldtype": "Date", "insert_after": "received_on", "module": MODULE},
		{"fieldname": "note", "label": "Note", "fieldtype": "Small Text", "insert_after": "sent_on", "module": MODULE},
		_hidden("auto_template", "Data", "note", "Filled From Template"),
		_hidden("auto_responsible_party", "Data", "auto_template", "Template Responsible Party"),
		_hidden("auto_due_date", "Date", "auto_responsible_party", "Template Due Date"),
		_hidden("auto_is_mandatory", "Check", "auto_due_date", "Template Mandatory"),
	],
	"Document Template Item": [
		{"fieldname": "responsible_party", "label": "Responsible Party", "fieldtype": "Select", "options": "\n" + RESPONSIBLE_PARTIES, "insert_after": "is_mandatory", "in_list_view": 1, "columns": 2, "module": MODULE},
		{"fieldname": "due_basis", "label": "Due Based On", "fieldtype": "Select", "options": "\n" + DUE_BASES, "insert_after": "responsible_party", "in_list_view": 1, "columns": 2, "module": MODULE},
		{"fieldname": "due_offset_days", "label": "Due Offset (Days)", "fieldtype": "Int", "insert_after": "due_basis", "in_list_view": 1, "columns": 1, "description": "Negative = before the date, positive = after.", "module": MODULE},
		{"fieldname": "only_for_incoterms", "label": "Only for Incoterms", "fieldtype": "Data", "insert_after": "due_offset_days", "description": "Comma separated, e.g. CIF. Blank = all.", "module": MODULE},
		{"fieldname": "only_for_item_groups", "label": "Only for Item Groups", "fieldtype": "Data", "insert_after": "only_for_incoterms", "description": "Applies if the shipment has an item in one of these groups. Blank = all.", "module": MODULE},
		{"fieldname": "not_for_item_groups", "label": "Not for Item Groups", "fieldtype": "Data", "insert_after": "only_for_item_groups", "description": "Skipped if every item is in these groups.", "module": MODULE},
	],
	"Export Shipment": [
		{"fieldname": "freight_forwarder", "label": "Freight Forwarder", "fieldtype": "Link", "options": "Supplier", "insert_after": "cha", "module": MODULE},
		{"fieldname": "document_status", "label": "Document Status", "fieldtype": "Select", "options": DOCUMENT_STATUSES, "default": "Pending", "insert_after": "document_template", "read_only": 1, "in_list_view": 1, "in_standard_filter": 1, "no_copy": 1, "module": MODULE},
		{"fieldname": "documents_pending", "label": "Documents Pending", "fieldtype": "Int", "insert_after": "document_status", "read_only": 1, "no_copy": 1, "module": MODULE},
		{"fieldname": "documents_late", "label": "Documents Late", "fieldtype": "Int", "insert_after": "documents_pending", "read_only": 1, "no_copy": 1, "module": MODULE},
		{"fieldname": "document_summary", "label": "Document Summary", "fieldtype": "Small Text", "insert_after": "documents_late", "read_only": 1, "hidden": 1, "no_copy": 1, "module": MODULE},
	],
}

# exim has export fields on Sales Order but none on Quotation. Same fieldnames as exim's
# Sales Order fields, so ERPNext's Quotation -> Sales Order mapping carries them over.
EXPORT_QUOTATION_FIELDS = {
	"Quotation": [
		{"fieldname": "export_details_section", "label": "Export Details", "fieldtype": "Section Break", "insert_after": "named_place", "collapsible": 0, "module": MODULE},
		{"fieldname": "port_of_loading", "label": "Port of Loading", "fieldtype": "Link", "options": "Port Details", "insert_after": "export_details_section", "module": MODULE},
		{"fieldname": "port_of_discharge", "label": "Port of Discharge", "fieldtype": "Link", "options": "Port Details", "insert_after": "port_of_loading", "module": MODULE},
		{"fieldname": "final_destination", "label": "Final Destination", "fieldtype": "Data", "insert_after": "port_of_discharge", "module": MODULE},
		{"fieldname": "pre_carriage_by", "label": "Pre-Carriage By", "fieldtype": "Select", "options": "\nBY TRAIN\nBY ROAD\nBY SEA\nBY AIR", "insert_after": "final_destination", "module": MODULE},
		{"fieldname": "place_of_precarrier", "label": "Place of Receipt by Pre-Carrier", "fieldtype": "Data", "insert_after": "pre_carriage_by", "module": MODULE},
		{"fieldname": "export_details_col", "fieldtype": "Column Break", "insert_after": "place_of_precarrier", "module": MODULE},
		{"fieldname": "country_of_origin", "label": "Country of Origin", "fieldtype": "Link", "options": "Country", "default": "India", "insert_after": "export_details_col", "module": MODULE},
		{"fieldname": "country_of_destination", "label": "Country of Destination", "fieldtype": "Link", "options": "Country", "insert_after": "country_of_origin", "module": MODULE},
		{"fieldname": "shipment_period", "label": "Shipment Period", "fieldtype": "Data", "insert_after": "country_of_destination", "description": "e.g. Within 30 days of advance", "module": MODULE},
		{"fieldname": "packing_details", "label": "Packing", "fieldtype": "Data", "default": "25 kg PP bags", "insert_after": "shipment_period", "module": MODULE},
		{"fieldname": "marks_and_no", "label": "Marks and Numbers", "fieldtype": "Small Text", "insert_after": "packing_details", "module": MODULE},
		{"fieldname": "partial_shipment", "label": "Partial Shipment Allowed", "fieldtype": "Check", "insert_after": "marks_and_no", "module": MODULE},
		{"fieldname": "trans_shipment", "label": "Trans-shipment Allowed", "fieldtype": "Check", "insert_after": "partial_shipment", "module": MODULE},
		# internal link back to the costing; never printed
		{"fieldname": "export_costing", "label": "Export Costing", "fieldtype": "Link", "options": "Export Costing", "insert_after": "opportunity", "read_only": 1, "hidden": 1, "print_hide": 1, "no_copy": 1, "report_hide": 1, "module": MODULE},
	],
	"Sales Order": [
		{"fieldname": "final_destination", "label": "Final Destination", "fieldtype": "Data", "insert_after": "port_of_discharge", "module": MODULE},
		{"fieldname": "shipment_period", "label": "Shipment Period", "fieldtype": "Data", "insert_after": "final_destination", "module": MODULE},
		{"fieldname": "packing_details", "label": "Packing", "fieldtype": "Data", "insert_after": "shipment_period", "module": MODULE},
	],
}

from trusfarm_demo.demo_ref import DEMO_REF_DOCTYPES

# read-only tag filled by demo scripts (trusfarm_demo.demo_ref), to find and remove demo records
DEMO_REF_FIELDS = {
	doctype: [
		{"fieldname": "demo_ref", "label": "Data Set", "fieldtype": "Data", "read_only": 1, "hidden": 1, "no_copy": 1, "in_standard_filter": 0, "allow_on_submit": 1, "print_hide": 1, "module": MODULE}
	]
	for doctype in DEMO_REF_DOCTYPES
}

# Fields exim's code reads but never creates.
# exim/exim/doc_events/import_shipment_links.py:60 (set_container_on_quality_inspection) reads
# Purchase Receipt.import_shipment, and set_import_shipment_on_receipt fills it "if the field
# exists", but exim's fixtures only add it to Purchase Order and Purchase Invoice. Without it,
# every Quality Inspection against a Purchase Receipt fails with "Unknown column 'import_shipment'".
EXIM_MISSING_FIELDS = {
	"Purchase Receipt": [
		{"fieldname": "import_shipment", "label": "Import Shipment", "fieldtype": "Link", "options": "Import Shipment", "insert_after": "supplier", "read_only": 1, "no_copy": 1, "module": MODULE},
	],
}

CUSTOM_FIELDS = {
	**DOCUMENT_TRACKER_FIELDS,
	**EXIM_MISSING_FIELDS,
	**EXPORT_QUOTATION_FIELDS,
	"Item": [
		{
			# Named `variety` because exim's make_export_shipment already copies Item.variety
			# into Export Shipment Item.variety (export_shipment.py, make_export_shipment).
			"fieldname": "variety",
			"label": "Grade",
			"fieldtype": "Data",
			"insert_after": "item_group",
			"in_standard_filter": 1,
			"description": "Copied to Variety on Export Shipment Item.",
			"module": MODULE,
		},
	],
}

# (doctype, fieldname, property, value, property type)
PROPERTY_SETTERS = [
	# rows added by hand on an Export Shipment also pick up the grade
	("Export Shipment Item", "variety", "fetch_from", "item_code.variety", "Small Text"),
	("Export Shipment Item", "variety", "fetch_if_empty", "1", "Check"),
	# document tracker grid: exim's old status leaves the grid, tracker columns fit in 10
	("Required Document", "status", "in_list_view", "0", "Check"),
	("Required Document", "document_type", "columns", "2", "Int"),
	("Required Document", "attachment", "columns", "1", "Int"),
	("Required Document", "is_mandatory", "columns", "1", "Int"),
	("Document Template Item", "document_type", "columns", "3", "Int"),
	("Document Template Item", "is_mandatory", "columns", "1", "Int"),
	("Export Shipment", "document_template", "default", "Agri Export Set", "Text"),
	# exim/exim/doctype/export_shipment/export_shipment.json:286 fetches vessel_name from
	# sales_order.vessel_no, a column Sales Order does not have, so any shipment linked to an order
	# fails on save. The vessel is still copied by exim's own mapper and can be typed in.
	("Export Shipment", "vessel_name", "fetch_from", "", "Small Text"),
	# exim/fixtures/custom_field.json gives Sales Invoice Item.duty_drawback_rate a default of 1.5
	# and never reads the Item, so every export invoice booked 1.5% drawback. Take it from the Item.
	("Sales Invoice Item", "duty_drawback_rate", "default", "", "Text"),
	("Sales Invoice Item", "duty_drawback_rate", "fetch_from", "item_code.duty_drawback_rate", "Small Text"),
	# ERPNext stores the item's valuation rate (the supplier cost) and gross profit on quotation
	# lines; keep them off the Quotation form (they are already off the print)
	("Quotation Item", "valuation_rate", "hidden", "1", "Check"),
	("Quotation Item", "gross_profit", "hidden", "1", "Check"),
]


# Lead form: keep what an export sales person fills (who, company, contact, country, industry,
# source, status, owner). Hidden, never deleted; none of these fields is mandatory.
LEAD_HIDDEN = (
	"naming_series", "salutation", "middle_name", "gender", "type", "request_type", "phone_ext",
	"no_of_employees", "annual_revenue", "market_segment", "territory", "fax",
	"utm_medium", "utm_campaign", "utm_content",
	"qualification_tab", "qualification_status", "qualified_by", "qualified_on",
	"other_info_tab", "company", "language", "disabled", "unsubscribed", "blog_subscriber",
)
LEAD_PROPERTY_SETTERS = [("Lead", f, "hidden", "1", "Check") for f in LEAD_HIDDEN] + [
	# the section holding Source was hidden by site setup (system-generated setter); show it with Source only
	("Lead", "utm_analytics_section", "hidden", "0", "Check"),
	("Lead", "utm_analytics_section", "label", "Lead Source", "Data"),
	("Lead", "organization_section", "label", "Company", "Data"),
	("Lead", "company_name", "label", "Company Name", "Data"),
	("Lead", "address_section", "label", "Location", "Data"),
]
PROPERTY_SETTERS = PROPERTY_SETTERS + LEAD_PROPERTY_SETTERS


def apply():
	create_custom_fields(CUSTOM_FIELDS, update=True)
	create_custom_fields(DEMO_REF_FIELDS, update=True)
	for doctype, fieldname, prop, value, prop_type in PROPERTY_SETTERS:
		make_property_setter(
			doctype, fieldname, prop, value, prop_type, validate_fields_for_doctype=False, is_system_generated=False
		)
	# the Export Quotation print opens first on every Quotation
	make_property_setter("Quotation", None, "default_print_format", "Export Quotation", "Data", for_doctype=True, validate_fields_for_doctype=False, is_system_generated=False)
	for doctype in ("Quotation", "Item", "Export Shipment Item", "Export Shipment", "Required Document", "Document Template Item"):
		frappe.clear_cache(doctype=doctype)
	settings_defaults()


def settings_defaults():
	"""Fill TrusFarm Export Settings from its field defaults the first time; never overwrite a saved value."""
	if not frappe.db.exists("DocType", "TrusFarm Export Settings"):
		return
	doc = frappe.get_doc("TrusFarm Export Settings")
	# a single shows its field defaults before anything is stored; store them on the first run
	stored = {f for (f,) in frappe.db.sql("select field from `tabSingles` where doctype = 'TrusFarm Export Settings' and ifnull(value, '') != ''")}
	changed = False
	for df in doc.meta.fields:
		# a field added later (e.g. low_margin_percent) is stored too, never overwriting a saved value
		if df.default and df.fieldname not in stored:
			doc.set(df.fieldname, df.default)
			changed = True
	if changed:
		doc.save(ignore_permissions=True)

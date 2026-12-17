"""Documents Due: every required document not yet received, late ones first.
Rules: trusfarm_demo.export_rules (late = mandatory, not received, due date passed)."""

import frappe
from frappe import _

from trusfarm_demo.export_rules import document_rows


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = document_rows()
	if filters.responsible_party:
		rows = [r for r in rows if r.responsible_party == filters.responsible_party]
	if filters.export_shipment:
		rows = [r for r in rows if r.export_shipment == filters.export_shipment]
	if filters.only_late:
		rows = [r for r in rows if r.is_late]
	return columns(), rows


def columns():
	return [
		{"fieldname": "export_shipment", "label": _("Shipment"), "fieldtype": "Link", "options": "Export Shipment", "width": 100},
		{"fieldname": "demo_ref", "label": _("Ref"), "fieldtype": "Data", "width": 70},
		{"fieldname": "customer_name", "label": _("Buyer"), "fieldtype": "Data", "width": 190},
		{"fieldname": "document_type", "label": _("Document"), "fieldtype": "Link", "options": "Document Type", "width": 180},
		{"fieldname": "tracker_status", "label": _("Status"), "fieldtype": "Data", "width": 120},
		{"fieldname": "is_mandatory", "label": _("Mandatory"), "fieldtype": "Check", "width": 85},
		{"fieldname": "responsible_party", "label": _("Responsible Party"), "fieldtype": "Data", "width": 140},
		{"fieldname": "responsible_person", "label": _("Person"), "fieldtype": "Data", "width": 140},
		{"fieldname": "due_date", "label": _("Due Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "days_late", "label": _("Days Late"), "fieldtype": "Int", "width": 90},
	]

"""GST 90-Day Tracker: goods bought at 0.1% GST must be exported within the set days of the supplier's
invoice. Rules and limits: trusfarm_demo.export_rules and TrusFarm Export Settings."""

import frappe
from frappe import _

from trusfarm_demo.export_rules import gst_rows


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = gst_rows()
	if filters.supplier:
		rows = [r for r in rows if r.supplier == filters.supplier]
	if filters.status:
		rows = [r for r in rows if r.status == filters.status]
	if filters.only_attention:
		rows = [r for r in rows if r.color != "green"]
	return columns(), rows


def columns():
	return [
		{"fieldname": "supplier", "label": _("Supplier"), "fieldtype": "Link", "options": "Supplier", "width": 190},
		{"fieldname": "purchase_invoice", "label": _("Purchase Invoice"), "fieldtype": "Link", "options": "Purchase Invoice", "width": 130},
		{"fieldname": "bill_no", "label": _("Supplier Invoice No"), "fieldtype": "Data", "width": 140},
		{"fieldname": "invoice_date", "label": _("Invoice Date"), "fieldtype": "Date", "width": 105},
		{"fieldname": "sales_order", "label": _("Order"), "fieldtype": "Link", "options": "Sales Order", "width": 150},
		{"fieldname": "demo_ref", "label": _("Ref"), "fieldtype": "Data", "width": 70},
		{"fieldname": "goods_value", "label": _("Goods Value (INR)"), "fieldtype": "Currency", "width": 140},
		{"fieldname": "last_export_date", "label": _("Last Export Date"), "fieldtype": "Date", "width": 120},
		{"fieldname": "shipping_bill_date", "label": _("Shipping Bill Date"), "fieldtype": "Date", "width": 125},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 90},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 130},
	]

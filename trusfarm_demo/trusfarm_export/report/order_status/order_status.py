"""Order Status: one row per submitted Sales Order. Rules live in trusfarm_demo.export_rules."""

import frappe
from frappe import _

from trusfarm_demo.export_rules import order_rows


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = order_rows()
	if filters.customer:
		rows = [r for r in rows if r.customer == filters.customer]
	if filters.documents:
		rows = [r for r in rows if r.documents.split(" (")[0] == filters.documents]
	if filters.goods:
		rows = [r for r in rows if r.goods == filters.goods]
	if filters.money:
		rows = [r for r in rows if r.money == filters.money]
	if filters.only_late:
		rows = [r for r in rows if r.is_late]
	return columns(), rows


def columns():
	return [
		{"fieldname": "sales_order", "label": _("Order"), "fieldtype": "Link", "options": "Sales Order", "width": 150},
		{"fieldname": "demo_ref", "label": _("Ref"), "fieldtype": "Data", "width": 70},
		{"fieldname": "customer_name", "label": _("Buyer"), "fieldtype": "Data", "width": 190},
		{"fieldname": "item_name", "label": _("Item"), "fieldtype": "Data", "width": 200},
		{"fieldname": "value", "label": _("Value"), "fieldtype": "Currency", "options": "currency", "width": 110},
		{"fieldname": "supplier", "label": _("Supplier"), "fieldtype": "Link", "options": "Supplier", "width": 170},
		{"fieldname": "export_shipment", "label": _("Shipment"), "fieldtype": "Link", "options": "Export Shipment", "width": 95},
		{"fieldname": "etd", "label": _("ETD"), "fieldtype": "Date", "width": 95},
		{"fieldname": "eta", "label": _("ETA"), "fieldtype": "Date", "width": 95},
		{"fieldname": "documents", "label": _("Documents"), "fieldtype": "Data", "width": 170},
		{"fieldname": "goods", "label": _("Goods"), "fieldtype": "Data", "width": 125},
		{"fieldname": "money", "label": _("Money"), "fieldtype": "Data", "width": 135},
		{"fieldname": "next_action", "label": _("Next Action"), "fieldtype": "Data", "width": 300},
		{"fieldname": "currency", "label": _("Currency"), "fieldtype": "Link", "options": "Currency", "hidden": 1},
	]

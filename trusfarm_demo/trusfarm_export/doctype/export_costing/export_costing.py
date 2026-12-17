# Copyright (c) 2026, Flitz Interactive and contributors
# For license information, please see license.txt

"""Export Costing: the cost and margin behind one quoted item.

Internal only. The supplier's rate, the costs and the margin stay on this document; the
Quotation made from it carries only the item, quantity and USD selling price.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

TRANSPORT_ITEM = "Transport to Port"


def calculate(values):
	"""All amounts from the inputs. INR unless the key ends in _usd; margin % is on sales."""
	v = frappe._dict(values)
	rate = flt(v.exchange_rate)
	qty = flt(v.qty)
	out = frappe._dict()
	out.goods_cost = flt(qty * flt(v.supplier_rate), 2)
	out.freight_inr = flt(flt(v.freight_usd) * rate, 2)
	out.insurance_inr = flt(flt(v.insurance_usd) * rate, 2)
	out.total_cost = flt(
		out.goods_cost + flt(v.transport_charges) + flt(v.cha_port_charges) + out.freight_inr + out.insurance_inr, 2
	)
	out.sales_usd = flt(qty * flt(v.selling_rate_usd), 2)
	out.sales_inr = flt(out.sales_usd * rate, 2)
	out.margin = flt(out.sales_inr - out.total_cost, 2)
	out.margin_percent = flt(out.margin / out.sales_inr * 100, 2) if out.sales_inr else 0
	out.fob_value = flt(out.sales_inr - out.freight_inr - out.insurance_inr, 2)
	out.fob_value_usd = flt(out.sales_usd - flt(v.freight_usd) - flt(v.insurance_usd), 2)
	out.expected_rodtep = flt(out.fob_value * flt(v.rodtep_percent) / 100, 2)
	out.expected_profit = flt(out.margin + out.expected_rodtep, 2)
	# price that gives the target margin on sales: sales = total cost / (1 - target)
	target = flt(v.target_margin_percent)
	if target and target < 100 and qty and rate:
		out.suggested_rate_usd = flt(out.total_cost / (1 - target / 100) / rate / qty, 2)
	else:
		out.suggested_rate_usd = 0
	return out


class ExportCosting(Document):
	def validate(self):
		# named selling_currency, not currency: Frappe fills a field called "currency" from the
		# global default currency (INR) on new records, ahead of the field's own default
		self.selling_currency = self.selling_currency or "USD"
		self.company_currency = self.company_currency or frappe.get_cached_value("Company", self.company, "default_currency")
		if self.supplier_quotation and frappe.db.get_value("Supplier Quotation", self.supplier_quotation, "docstatus") != 1:
			frappe.throw(_("Supplier Quotation {0} is not submitted.").format(frappe.bold(self.supplier_quotation)))
		if flt(self.exchange_rate) <= 0:
			frappe.throw(_("Exchange Rate must be more than zero."))
		self.update(calculate(self.as_dict()))


def default_exchange_rate(company, date=None):
	from erpnext.setup.utils import get_exchange_rate

	company_currency = frappe.get_cached_value("Company", company, "default_currency")
	return get_exchange_rate("USD", company_currency, date, args="for_selling") or 0


def supplier_quotation_values(supplier_quotation, item_code):
	"""The supplier's rate per stock unit (INR) for the item, and the transport charge on the quote."""
	sq = frappe.get_doc("Supplier Quotation", supplier_quotation)
	if sq.docstatus != 1:
		frappe.throw(_("Supplier Quotation {0} is not submitted.").format(frappe.bold(sq.name)))
	row = next((r for r in sq.items if r.item_code == item_code), None)
	if not row:
		frappe.throw(_("Item {0} is not on Supplier Quotation {1}.").format(frappe.bold(item_code), frappe.bold(sq.name)))
	# transport is a "Transport to Port" line on the quote, or a row in exim's port_charges table
	transport = sum(flt(r.base_amount) for r in sq.items if r.item_code == TRANSPORT_ITEM)
	transport += sum(
		flt(r.amount) * (flt(sq.conversion_rate) or 1) for r in sq.get("port_charges") or [] if r.charge_type == TRANSPORT_ITEM
	)
	return frappe._dict(
		supplier=sq.supplier,
		supplier_rate=flt(row.base_rate) / (flt(row.conversion_factor) or 1),
		transport_charges=transport,
		qty=flt(row.stock_qty) or flt(row.qty),
	)


@frappe.whitelist()
def get_calculation(values):
	"""Live figures for the form, from the same calculate() the save uses."""
	frappe.has_permission("Export Costing", "read", throw=True)
	return calculate(frappe.parse_json(values))


@frappe.whitelist()
def make_from_opportunity(opportunity, supplier_quotation, item_code):
	"""New Export Costing for an Opportunity, with rate and transport from a submitted Supplier Quotation."""
	frappe.has_permission("Export Costing", "create", throw=True)
	opp = frappe.get_doc("Opportunity", opportunity)
	values = supplier_quotation_values(supplier_quotation, item_code)
	opp_row = next((r for r in opp.items if r.item_code == item_code), None)
	doc = frappe.new_doc("Export Costing")
	doc.update(
		{
			"opportunity": opp.name,
			"company": opp.company,
			"supplier_quotation": supplier_quotation,
			"item_code": item_code,
			"qty": flt(opp_row.qty) if opp_row and opp_row.qty else values.qty,
			"supplier_rate": values.supplier_rate,
			"transport_charges": values.transport_charges,
			"exchange_rate": default_exchange_rate(opp.company),
			"rodtep_percent": frappe.db.get_value("Item", item_code, "meis_rate"),
		}
	)
	doc.update(calculate(doc.as_dict()))
	return doc


@frappe.whitelist()
def make_quotation(source_name, target_doc=None):
	"""USD Quotation for the Opportunity's party, with the costed item at the USD selling price.

	Built with ERPNext's own Opportunity -> Quotation mapping, then narrowed to the costed item.
	Nothing from the costing but quantity and selling price goes on the Quotation."""
	from erpnext.crm.doctype.opportunity.opportunity import make_quotation as opportunity_to_quotation

	costing = frappe.get_doc("Export Costing", source_name)
	costing.check_permission("read")
	if not flt(costing.selling_rate_usd):
		frappe.throw(_("Set the Selling Price per Unit (USD) first."))

	quotation = opportunity_to_quotation(costing.opportunity)
	quotation.currency = costing.selling_currency or "USD"
	quotation.conversion_rate = costing.exchange_rate
	quotation.export_costing = costing.name

	row = next((r for r in quotation.items if r.item_code == costing.item_code), None)
	if not row:
		row = quotation.append("items", {"item_code": costing.item_code})
	row.update({"qty": costing.qty, "uom": costing.uom, "stock_uom": costing.uom, "conversion_factor": 1, "rate": costing.selling_rate_usd, "price_list_rate": costing.selling_rate_usd})
	quotation.set("items", [row])

	quotation.run_method("set_missing_values")
	quotation.run_method("calculate_taxes_and_totals")
	return quotation


def link_quotation(doc, method=None):
	"""Quotation after_insert: note the Quotation on the Export Costing it came from."""
	if doc.get("export_costing") and frappe.db.exists("Export Costing", doc.export_costing):
		costing = frappe.get_doc("Export Costing", doc.export_costing)
		if not costing.quotation:
			costing.quotation = doc.name
			costing.save(ignore_permissions=True)

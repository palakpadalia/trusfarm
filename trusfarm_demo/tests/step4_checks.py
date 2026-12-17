"""Automated checks for step 4: Export Costing and the export print formats.

Run: bench --site trusfarm.local execute trusfarm_demo.tests.step4_checks.run --kwargs "{'pdf_dir': '/path/to/folder'}"

1. The test case from the plan through calculate(), with the exact expected numbers.
2. The full flow with temporary records: Opportunity -> submitted Supplier Quotation ->
   Create Export Costing -> Create Quotation. The supplier rate, costs and margin must not
   appear on the Quotation or its print.
3. A PDF of every export print format from temporary records (Quotation, Sales Order mapped
   from it, draft Sales Invoice), written to pdf_dir for a visual check.

Everything runs in one transaction that is rolled back at the end, and anything still found
is deleted, so no test record stays on the site.
"""

import os
import re

import frappe
from frappe.utils import add_days, flt, today

from trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing import (
	calculate,
	make_from_opportunity,
	make_quotation,
)

CUSTOMER = "Lionbay Spice Trading Pte Ltd"
SUPPLIER = "Kesarvan Agri Traders"
ITEM = "Cumin Seeds - Singapore Quality"

# the plan's test case and its expected numbers
CASE = dict(qty=14, supplier_rate=206000, transport_charges=21000, cha_port_charges=45000, freight_usd=600, insurance_usd=60, exchange_rate=90, selling_rate_usd=2650, rodtep_percent=1)
EXPECTED = dict(goods_cost=2884000, total_cost=3009400, sales_usd=37100, sales_inr=3339000, margin=329600, margin_percent=9.87, fob_value=3279600, expected_rodtep=32796, expected_profit=362396)
# numbers that must never reach the buyer, as they might be printed
SECRET_NUMBERS = ["206000", "2,06,000", "206,000", "3009400", "30,09,400", "3,009,400", "329600", "3,29,600", "329,600", "2884000", "28,84,000"]


class Checks:
	def __init__(self):
		self.rows = []

	def eq(self, name, got, expected):
		self.rows.append((name, got == expected, f"got {got!r}, expected {expected!r}"))

	def true(self, name, ok, detail=""):
		self.rows.append((name, bool(ok), detail))

	def report(self):
		width = max(len(r[0]) for r in self.rows)
		for name, ok, detail in self.rows:
			print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {'' if ok else detail}")
		failed = sum(1 for r in self.rows if not r[1])
		print(f"\n{len(self.rows) - failed} passed, {failed} failed")
		return failed


def text_of(html):
	return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def leaks(text):
	plain = text.replace(" ", "")
	return [n for n in SECRET_NUMBERS if n in plain]


def run(pdf_dir=None):
	c = Checks()
	created = []
	try:
		# 1. the test case
		got = calculate(CASE)
		for field, expected in EXPECTED.items():
			c.eq(f"Test case: {field}", flt(got[field], 2), flt(expected, 2))
		got_target = calculate({**CASE, "target_margin_percent": 9.87})
		c.true("Target margin 9.87% suggests about USD 2,650", abs(got_target.suggested_rate_usd - 2650) < 0.5, got_target.suggested_rate_usd)

		# 2. the full flow
		opp = frappe.get_doc(
			{
				"doctype": "Opportunity",
				"opportunity_from": "Customer",
				"party_name": CUSTOMER,
				"company": "TrusFarm",
				"currency": "USD",
				"items": [{"item_code": ITEM, "qty": 14, "uom": "MT", "rate": 2650}],
			}
		).insert()
		created.append(("Opportunity", opp.name))
		sq = frappe.get_doc(
			{
				"doctype": "Supplier Quotation",
				"supplier": SUPPLIER,
				"company": "TrusFarm",
				"opportunity": opp.name,
				"items": [
					{"item_code": ITEM, "qty": 14, "rate": 206000, "uom": "MT", "conversion_factor": 1},
					{"item_code": "Transport to Port", "qty": 1, "rate": 21000, "uom": "Nos", "conversion_factor": 1},
				],
			}
		).insert()
		sq.submit()
		created.append(("Supplier Quotation", sq.name))

		costing = make_from_opportunity(opp.name, sq.name, ITEM)
		c.eq("From Supplier Quotation: rate per MT", flt(costing.supplier_rate, 2), 206000.0)
		c.eq("From Supplier Quotation: transport", flt(costing.transport_charges, 2), 21000.0)
		c.eq("From Opportunity: quantity", flt(costing.qty, 3), 14.0)
		c.eq("Default exchange rate", flt(costing.exchange_rate, 4), 90.0)
		c.eq("RoDTEP % from item", flt(costing.rodtep_percent, 2), 1.0)
		costing.update({"cha_port_charges": 45000, "freight_usd": 600, "insurance_usd": 60, "selling_rate_usd": 2650})
		costing.insert()
		created.append(("Export Costing", costing.name))
		for field, expected in EXPECTED.items():
			c.eq(f"Saved costing: {field}", flt(costing.get(field), 2), flt(expected, 2))

		quotation = make_quotation(costing.name)
		quotation.update(
			{
				"valid_till": add_days(today(), 15),
				"incoterm": "CIF",
				"named_place": "Singapore",
				"port_of_loading": "Mundra",
				"port_of_discharge": "Singapore",
				"final_destination": "Singapore",
				"country_of_destination": "Singapore",
				"shipment_period": "Within 30 days of advance",
				"marks_and_no": "LIONBAY / SINGAPORE / CUMIN SQ",
				"payment_terms_template": "30% Advance, 70% Against BL",
			}
		)
		quotation.insert()
		created.append(("Quotation", quotation.name))
		c.eq("Quotation currency and rate", (quotation.currency, flt(quotation.conversion_rate, 2)), ("USD", 90.0))
		c.eq("Quotation has only the costed item", [(r.item_code, flt(r.qty, 3), flt(r.rate, 2)) for r in quotation.items], [(ITEM, 14.0, 2650.0)])
		c.eq("Quotation total USD 37,100 (no GST on export)", flt(quotation.grand_total, 2), 37100.0)
		c.eq("Quotation party", (quotation.quotation_to, quotation.party_name), ("Customer", CUSTOMER))
		c.eq("Costing remembers its Quotation", frappe.db.get_value("Export Costing", costing.name, "quotation"), quotation.name)
		# ERPNext keeps the item's valuation rate and gross profit on quotation lines; they are hidden
		# (decision in step 6). Everything a user can see on the Quotation must be free of the cost.
		hidden = {"export_costing", "valuation_rate", "gross_profit"}
		visible = {k: v for k, v in quotation.as_dict().items() if k not in hidden and k != "items"}
		visible["items"] = [{k: v for k, v in row.items() if k not in hidden} for row in quotation.as_dict()["items"]]
		c.eq("No supplier rate, cost or margin in visible Quotation data", leaks(frappe.as_json(visible)), [])
		qmeta = frappe.get_meta("Quotation Item")
		c.true("Valuation Rate and Gross Profit hidden on Quotation lines", qmeta.get_field("valuation_rate").hidden and qmeta.get_field("gross_profit").hidden)

		# 3. print formats
		so = make_sales_order_from(quotation)
		created.append(("Sales Order", so.name))
		c.eq("Export fields carried Quotation -> Sales Order", (so.port_of_loading, so.port_of_discharge, so.shipment_period), ("Mundra", "Singapore", "Within 30 days of advance"))

		batch = frappe.get_doc({"doctype": "Batch", "batch_id": "TEST-STEP4-0001", "item": ITEM, "manufacturing_date": add_days(today(), -30), "expiry_date": add_days(today(), 700)}).insert()
		created.append(("Batch", batch.name))
		si = make_sales_invoice(quotation, batch.name)
		created.append(("Sales Invoice", si.name))

		renders = [
			("Export Proforma Invoice", "Quotation", quotation.name),
			("Export Proforma Invoice - Sales Order", "Sales Order", so.name),
			("Export Commercial Invoice", "Sales Invoice", si.name),
			("Export Packing List", "Sales Invoice", si.name),
		]
		for print_format, doctype, name in renders:
			html = frappe.get_print(doctype, name, print_format)
			text = text_of(html)
			c.eq(f"{print_format}: no leaked cost or margin", leaks(text), [])
			c.true(f"{print_format}: no 'None' or empty labels", " None " not in f" {text} " and "no such element" not in text and "{{" not in text and not re.search(r":\s*(<b>\s*</b>|$)", html), "")
			c.true(f"{print_format}: logo, IEC and GSTIN, no demo word", "data:image/png;base64" in html and "DEMO" not in text.upper() and "IEC" in text and "GSTIN" in text)
			if print_format == "Export Packing List":
				c.true("Packing List: bags, weights, batch and expiry, no prices", "560" in text and "14,112.00" in text and "TEST-STEP4-0001" in text and "Expiry" in text and "2,650" not in text and "37,100" not in text, text[:300])
			else:
				c.true(f"{print_format}: USD rate, amount and words", "2,650.00" in text and "37,100.00" in text and "Thirty" in text)
			if print_format == "Export Commercial Invoice":
				c.true("Commercial Invoice: container, seal, vessel, LUT, bank", "TRFU1000001" in text and "SEAL-0001" in text and "TEST VESSEL" in text and "Letter of Undertaking" in text and "Kathiawar Trade Bank" in text)
			if pdf_dir:
				pdf = frappe.get_print(doctype, name, print_format, as_pdf=True)
				path = os.path.join(pdf_dir, f"{print_format.replace(' ', '_')}.pdf")
				with open(path, "wb") as f:
					f.write(pdf)
				c.true(f"{print_format}: PDF written", len(pdf) > 1000, path)
	except Exception:
		import traceback

		traceback.print_exc()
		c.true("Checks ran to the end", False, "crashed, see traceback above")
	finally:
		frappe.db.rollback()
		for doctype, name in reversed(created):
			if frappe.db.exists(doctype, name):
				doc = frappe.get_doc(doctype, name)
				if doc.docstatus == 1:
					doc.cancel()
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
		frappe.db.commit()
		left = [f"{d} {n}" for d, n in created if frappe.db.exists(d, n)]
		c.true("Temporary records deleted", not left, left)
	return c.report()


def make_sales_order_from(quotation):
	from erpnext.selling.doctype.quotation.quotation import make_sales_order

	quotation.submit()
	so = make_sales_order(quotation.name)
	so.delivery_date = add_days(today(), 30)
	for row in so.items:
		row.delivery_date = so.delivery_date
	so.po_no = "PO-LB-2026-117"
	so.po_date = today()
	so.insert()
	return so


def make_sales_invoice(quotation, batch):
	bank_account = frappe.db.get_value("Bank Account", {"company": "TrusFarm", "is_company_account": 1}, "name")
	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"customer": CUSTOMER,
			"company": "TrusFarm",
			"currency": "USD",
			"conversion_rate": 90,
			"posting_date": today(),
			"po_no": "PO-LB-2026-117",
			"incoterm": "CIF",
			"named_place": "Singapore",
			"port_of_loading": "Mundra",
			"port_of_discharge": "Singapore",
			"final_destination": "Singapore",
			"country_of_destination": "Singapore",
			"vessel_no": "TEST VESSEL V.123",
			"bl_no": "TESTBL0001",
			"marks_and_no": "LIONBAY / SINGAPORE / CUMIN SQ",
			"bank_account": bank_account,
			"payment_terms_template": "30% Advance, 70% Against BL",
			"container_detail": [{"container_no": "TRFU1000001", "size": "20'", "shipping_line_seal_no": "SEAL-0001"}],
			"items": [{"item_code": ITEM, "qty": 14, "rate": 2650, "uom": "MT", "use_serial_batch_fields": 1, "batch_no": batch}],
		}
	)
	si.insert()
	return si

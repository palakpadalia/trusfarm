"""Automated checks for the purchase print formats.

Run: bench --site trusfarm.local execute trusfarm_demo.tests.purchase_print_checks.run --kwargs "{'pdf_dir': '/path'}"

Temporary records: a Request for Quotation to two suppliers, then Purchase Order ->
Purchase Receipt (part rejected, batch) -> Purchase Invoice. Expected GST
is worked out by hand: 14 MT x 2,06,000 = 28,84,000 taxable; 0.1% merchant-export GST in
Gujarat = CGST 0.05% 1,442 + SGST 0.05% 1,442; total 28,86,884. Everything is rolled back
and anything left is deleted.
"""

import os
import re

import frappe
from frappe.utils import add_days, flt, today

from trusfarm_demo.tests.step4_checks import Checks, text_of

ITEM = "Cumin Seeds - Singapore Quality"
SUPPLIER = "Kesarvan Agri Traders"
SUPPLIER_2 = "Saurvali Agri Commodities"
WAREHOUSE = "Halvad Warehouse - TF"


def run(pdf_dir=None):
	c = Checks()
	created = []
	try:
		rfq = frappe.get_doc(
			{
				"doctype": "Request for Quotation",
				"company": "TrusFarm",
				"transaction_date": today(),
				"schedule_date": add_days(today(), 10),
				"message_for_supplier": "Please send your best rate for the lot below.",
				"suppliers": [{"supplier": SUPPLIER}, {"supplier": SUPPLIER_2}],
				"items": [{"item_code": ITEM, "qty": 14, "uom": "MT", "conversion_factor": 1, "schedule_date": add_days(today(), 10), "warehouse": WAREHOUSE}],
			}
		).insert()
		created.append(("Request for Quotation", rfq.name))

		from erpnext.controllers.accounts_controller import get_taxes_and_charges

		po = frappe.get_doc(
			{
				"doctype": "Purchase Order",
				"company": "TrusFarm",
				"supplier": SUPPLIER,
				"transaction_date": today(),
				"schedule_date": add_days(today(), 10),
				"set_warehouse": WAREHOUSE,
				"taxes_and_charges": "Input GST In-state - TF",
				"payment_terms_template": "30% Advance, 70% Against BL",
				"items": [{"item_code": ITEM, "qty": 14, "rate": 206000, "uom": "MT", "schedule_date": add_days(today(), 10), "warehouse": WAREHOUSE}],
			}
		)
		# the form loads the template's rows when it is picked; in code we load them the same way
		po.set("taxes", get_taxes_and_charges("Purchase Taxes and Charges Template", "Input GST In-state - TF"))
		po.insert()
		created.append(("Purchase Order", po.name))
		c.eq("PO taxable value", flt(po.net_total, 2), 2884000.0)
		c.eq("PO GST at 0.1% (CGST + SGST)", flt(po.total_taxes_and_charges, 2), 2884.0)
		c.eq("PO line CGST / SGST", (flt(po.items[0].cgst_amount, 2), flt(po.items[0].sgst_amount, 2)), (1442.0, 1442.0))
		c.eq("PO total", flt(po.rounded_total or po.grand_total, 2), 2886884.0)
		po.submit()

		from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice, make_purchase_receipt

		batch = frappe.get_doc({"doctype": "Batch", "batch_id": "TEST-GRN-0001", "item": ITEM, "manufacturing_date": today(), "expiry_date": add_days(today(), 730)}).insert()
		created.append(("Batch", batch.name))
		pr = make_purchase_receipt(po.name)
		row = pr.items[0]
		row.update({"received_qty": 14, "qty": 13.8, "rejected_qty": 0.2, "rejected_warehouse": "Stores - TF", "use_serial_batch_fields": 1, "batch_no": batch.name})
		pr.update({"supplier_delivery_note": "CH-2026-0457", "transporter_name": "Halvadi Roadways", "vehicle_no": "GJ36X1234", "lr_no": "LR-88213", "lr_date": today()})
		pr.insert()
		created.append(("Purchase Receipt", pr.name))
		# No Quality Inspection here: the items do not have "Inspection Required before Purchase"
		# switched on, and ERPNext refuses a QI for them; the GRN shows QC as Pending.

		pi = make_purchase_invoice(po.name)
		pi.update({"bill_no": "KAT/2026/118", "bill_date": today()})
		pi.insert()
		created.append(("Purchase Invoice", pi.name))
		c.eq("PI total matches PO", flt(pi.rounded_total or pi.grand_total, 2), 2886884.0)

		renders = [
			("TrusFarm Request for Quotation", "Request for Quotation", rfq.name),
			("TrusFarm Purchase Order", "Purchase Order", po.name),
			("TrusFarm Goods Receipt Note", "Purchase Receipt", pr.name),
			("TrusFarm Purchase Invoice", "Purchase Invoice", pi.name),
		]
		for print_format, doctype, name in renders:
			html = frappe.get_print(doctype, name, print_format)
			text = text_of(html)
			c.true(f"{print_format}: no 'None' or empty labels", " None " not in f" {text} " and "no such element" not in text and "{{" not in text and not re.search(r":\s*<b>\s*</b>", html), "")
			c.true(f"{print_format}: logo, TrusFarm GSTIN, no demo word", "data:image/png;base64" in html and "DEMO" not in text.upper() and "24AAACD0001A1Z0" in text)
			c.true(f"{print_format}: item, grade, qty in MT", "Cumin Seeds - Singapore Quality" in text and "Grade: Singapore Quality" in text and "14.000" in text)
			if print_format == "TrusFarm Request for Quotation":
				# ERPNext prints an RFQ once per supplier: the first one unless a vendor is picked
				c.true("RFQ: addressed to the first supplier, quality limits, no price", "Kesarvan Agri Traders" in text and "24AABFD1001K1Z6" in text and "Moisture (%) max 12" in text and "Purity (%) min 99" in text and "2,06,000" not in text, text[:400])
				rfq.vendor = SUPPLIER_2
				other = text_of(frappe.get_print(doctype, name, print_format, doc=rfq))
				c.true("RFQ: copy for the second supplier is addressed to them", "Saurvali Agri Commodities" in other and "Kesarvan Agri Traders" not in other)
				rfq.vendor = None
			if print_format == "TrusFarm Purchase Order":
				c.true("PO: supplier GSTIN, rate, 0.1% GST, total in Indian format", "24AABFD1001K1Z6" in text and "2,06,000.00" in text and "0.1%" in text and "1,442.00" in text and "28,86,884.00" in text and "Moisture (%) max 12" in text, text[:600])
			if print_format == "TrusFarm Goods Receipt Note":
				c.true("GRN: received / accepted / rejected, bags, batch, expiry, QC, no prices", all(s in text for s in ("14.000", "13.800", "0.200", "560", "TEST-GRN-0001", "Expiry", "Pending", "CH-2026-0457", "GJ36X1234", po.name)) and "2,06,000" not in text, text[:600])
			if print_format == "TrusFarm Purchase Invoice":
				c.true("PI: supplier bill no., CGST + SGST split, total", "KAT/2026/118" in text and "CGST + SGST" in text and "28,86,884.00" in text and po.name in text, text[:600])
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

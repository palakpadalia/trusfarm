"""Checks for order TF-01: step, document, expected, actual, pass/fail; then the General Ledger.

Run: bench --site trusfarm.local execute trusfarm_demo.demo.tf01_checks.run

Reads everything back from the database (and runs exim's supplier comparison report), so it
checks what is stored, not what the order script printed.
"""

import frappe
from frappe.utils import flt, getdate

from trusfarm_demo.demo.tf01 import CHOSEN, QUOTES, REF, find


def run():
	rows = []

	def check(step, doc, label, expected, actual, tolerance=0.01):
		if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
			ok = abs(flt(expected) - flt(actual)) <= tolerance
			show = lambda v: f"{flt(v):,.2f}"
		else:
			ok = expected == actual
			show = str
		rows.append((step, doc or "-", label, show(expected), show(actual), "PASS" if ok else "FAIL"))

	so, si, es = find("Sales Order"), find("Sales Invoice"), find("Export Shipment")

	# 1
	lead = find("Lead")
	check("1", lead, "Lead converted", "Converted", frappe.db.get_value("Lead", lead, "status"))
	check("1", find("Opportunity"), "Opportunity for buyer", "Lionbay Spice Trading Pte Ltd", frappe.db.get_value("Opportunity", find("Opportunity"), "party_name"))
	rfq = find("Request for Quotation")
	check("1", rfq, "RFQ suppliers", 3, len(frappe.get_all("Request for Quotation Supplier", filters={"parent": rfq})))

	# 2: exim's comparison report, landed price per MT
	from exim.exim.report.supplier_quotation_comparison_exim.supplier_quotation_comparison_exim import execute

	sq_dates = frappe.get_all("Supplier Quotation", filters={"demo_ref": REF}, pluck="transaction_date")
	result = execute(
		frappe._dict(company="TrusFarm", from_date=min(sq_dates), to_date=max(sq_dates), request_for_quotation=rfq,
			include_expired=1, amount_wise=1, status="Submitted", categorize_by="Categorize by Supplier")
	)
	landed = {}
	for r in result[1]:
		if r.get("supplier_name") in QUOTES and r.get("amount_landed_price_per_unit"):
			landed[r["supplier_name"]] = flt(r["amount_landed_price_per_unit"])
	for supplier, expected in zip(QUOTES, (208500, 207500, 209500)):
		check("2", find("Supplier Quotation", supplier=supplier), f"Landed per MT: {supplier}", expected, landed.get(supplier, 0))
	check("2", "-", "Cheapest landed", CHOSEN, min(landed, key=landed.get) if landed else "none")
	lowest_rate = min(QUOTES, key=lambda s: QUOTES[s][0])
	check("2", "-", "Lowest rate is not cheapest", "Gondalika Agro Traders, not cheapest", f"{lowest_rate}, {'not cheapest' if landed and lowest_rate != min(landed, key=landed.get) else 'cheapest'}")

	# 3
	costing = frappe.get_doc("Export Costing", find("Export Costing"))
	for field, expected in (("total_cost", 3009400), ("margin", 329600), ("expected_profit", 362396)):
		check("3", costing.name, f"Costing {field}", expected, flt(costing.get(field)))
	check("3", find("Quotation"), "Quotation USD", 37100, flt(frappe.db.get_value("Quotation", find("Quotation"), "grand_total")))
	check("3", so, "Sales Order USD", 37100, flt(frappe.db.get_value("Sales Order", so, "grand_total")))

	# 4
	adv = find("Payment Entry", reference_no="TF01-ADV")
	check("4", adv, "Advance USD", 11130, flt(frappe.db.get_value("Payment Entry", adv, "paid_amount")))

	# 5
	po, pr, qi, pi = find("Purchase Order"), find("Purchase Receipt"), find("Quality Inspection"), find("Purchase Invoice")
	check("5", po, "PO supplier", CHOSEN, frappe.db.get_value("Purchase Order", po, "supplier"))
	check("5", qi, "QI status", "Accepted", frappe.db.get_value("Quality Inspection", qi, "status"))
	batch = frappe.db.get_value("Purchase Receipt Item", {"parent": pr}, "batch_no")
	check("5", pr, "Batch with expiry", True, bool(batch and frappe.db.get_value("Batch", batch, "expiry_date")))
	stock_value = frappe.db.sql("select sum(stock_value_difference) from `tabStock Ledger Entry` where voucher_no=%s and is_cancelled=0", pr)[0][0]
	check("5", pr, "Stock value received", 2884000, flt(stock_value))
	pi_doc = frappe.get_doc("Purchase Invoice", pi)
	check("5", pi, "PI GST 0.1% (CGST + SGST)", 2884, flt(pi_doc.total_taxes_and_charges))
	check("5", pi, "Supplier invoice date (95 days ago)", str(frappe.utils.add_days(frappe.utils.today(), -95)), str(pi_doc.bill_date))

	# 6
	shipment = frappe.get_doc("Export Shipment", es)
	check("6", es, "Made from Sales Order", so, shipment.sales_order)
	check("6", es, "Total charges", 125400, flt(shipment.total_expenses))

	# 7
	inv = frappe.get_doc("Sales Invoice", si)
	check("7", find("Delivery Note"), "Delivery Note from shipment", es, frappe.db.get_value("Delivery Note", find("Delivery Note"), "export_shipment"))
	check("7", si, "Invoice from shipment", es, inv.export_shipment)
	check("7", si, "Incoterm / freight basis", "CIF / By Qty", f"{inv.incoterm} / {inv.freight_calculated}")
	check("7", si, "Exported under LUT (no IGST)", 0, inv.is_export_with_gst)
	check("7", si, "Advance allocated USD", 11130, sum(flt(a.allocated_amount) for a in inv.advances))
	check("7", si, "FOB value INR", 3279600, flt(inv.total_fob_value))
	check("7", si, "RoDTEP INR", 32796, flt(inv.total_meis))
	rodtep_jes = frappe.get_all("Journal Entry", filters={"voucher_type": "RODTEP Entry", "cheque_no": si, "docstatus": 1}, pluck="name")
	check("7", ", ".join(rodtep_jes), "RoDTEP Journal Entries", 1, len(rodtep_jes))
	brcs = frappe.get_all("BRC Management", filters={"invoice_no": si, "docstatus": ["<", 2]}, pluck="name")
	check("7", ", ".join(brcs), "BRC records", 1, len(brcs))

	# 8
	guard = frappe.db.get_value("Comment", {"reference_doctype": "Export Shipment", "reference_name": es, "content": ["like", "TF-01 check:%"]}, "content") or ""
	check("8", es, "Shipped On refused without documents", True, "Shipping documents missing" in guard or "Before the shipment is marked" in guard)
	check("8", es, "Shipping bill, BL, vessel on shipment", True, bool(shipment.shipping_bill_no and shipment.bl_no and shipment.vessel_name))
	check("8", si, "Shipping bill on invoice", "4815201", inv.shipping_bill_number)
	check("8", es, "Net value after charges", 329600, flt(shipment.net_value_after_charges))

	# 9
	bal = find("Payment Entry", reference_no="TF01-BAL")
	check("9", bal, "Balance USD", 25970, flt(frappe.db.get_value("Payment Entry", bal, "paid_amount")))
	check("9", si, "Invoice outstanding", 0, flt(frappe.db.get_value("Sales Invoice", si, "outstanding_amount")))

	# 10
	brc = frappe.get_doc("BRC Management", brcs[0])
	check("10", brc.name, "BRC rows", "11130 + 25970", " + ".join(f"{flt(r.paid_amount):g}" for r in brc.brc_payment))
	check("10", brc.name, "BRC total", 37100, flt(brc.total_payment_receipt))
	check("10", brc.name, "BRC status", "Completed", frappe.db.get_value("BRC Management", brc.name, "status"))

	# 11
	claim = find("Rodtep Claim")
	check("11", claim, "RoDTEP claimed", 32796, flt(frappe.db.get_value("Rodtep Claim", claim, "total_debit_amount")))
	receivable = frappe.db.get_value("Company", "TrusFarm", "meis_receivable_account")
	rodtep_balance = frappe.db.sql(
		"""select sum(debit - credit) from `tabGL Entry` where account=%s and is_cancelled=0
		and voucher_no in (select name from `tabJournal Entry` where demo_ref=%s)""",
		(receivable, REF),
	)[0][0]
	check("11", claim, "RoDTEP receivable after claim", 0, flt(rodtep_balance))
	shipment.reload()
	check("11", es, "Shipment status", "Final Costing", shipment.status)
	check("11", es, "Documents", "Sent to Buyer", shipment.document_status)

	# dates run in step order
	dated = [
		("Opportunity", find("Opportunity"), "transaction_date"), ("Request for Quotation", rfq, "transaction_date"),
		("Supplier Quotation", find("Supplier Quotation", supplier=CHOSEN), "transaction_date"), ("Quotation", find("Quotation"), "transaction_date"),
		("Sales Order", so, "transaction_date"), ("Payment Entry", adv, "posting_date"), ("Purchase Order", po, "transaction_date"),
		("Purchase Receipt", pr, "posting_date"), ("Purchase Invoice", pi, "posting_date"), ("Sales Invoice", si, "posting_date"),
		("Export Shipment", es, "shipped_on"), ("Export Shipment", es, "arrived_on"), ("Export Shipment", es, "delivered_on"),
		("Payment Entry", bal, "posting_date"), ("Rodtep Claim", claim, "posting_date"),
	]
	dates = [getdate(frappe.db.get_value(d, n, f)) for d, n, f in dated]
	check("all", "-", "Dates in step order", True, all(a <= b for a, b in zip(dates, dates[1:])))

	widths = [max(len(str(r[i])) for r in rows + [("Step", "Document", "Check", "Expected", "Actual", "Result")]) for i in range(6)]
	header = ("Step", "Document", "Check", "Expected", "Actual", "Result")
	for r in [header] + rows:
		print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
	failed = sum(1 for r in rows if r[5] == "FAIL")
	print(f"\n{len(rows) - failed} passed, {failed} failed")

	# General Ledger
	print("\nGeneral Ledger")
	total = frappe.db.sql("select sum(debit), sum(credit) from `tabGL Entry` where company='TrusFarm' and is_cancelled=0")[0]
	print(f"  Company: debit {flt(total[0]):,.2f}  credit {flt(total[1]):,.2f}  difference {flt(total[0]) - flt(total[1]):,.2f}")
	unbalanced = frappe.db.sql(
		"""select voucher_type, voucher_no, sum(debit) - sum(credit) as diff from `tabGL Entry`
		where company='TrusFarm' and is_cancelled=0 group by voucher_type, voucher_no having abs(diff) > 0.005"""
	)
	print(f"  Vouchers that do not balance: {len(unbalanced)}" + (f" {unbalanced}" if unbalanced else ""))
	tf_vouchers = frappe.db.sql(
		"""select gle.voucher_type, gle.voucher_no, sum(gle.debit), sum(gle.credit) from `tabGL Entry` gle
		where gle.is_cancelled=0 and gle.voucher_no in (
			select name from `tabSales Invoice` where demo_ref=%(r)s union select name from `tabPurchase Invoice` where demo_ref=%(r)s
			union select name from `tabPurchase Receipt` where demo_ref=%(r)s union select name from `tabDelivery Note` where demo_ref=%(r)s
			union select name from `tabPayment Entry` where demo_ref=%(r)s union select name from `tabJournal Entry` where demo_ref=%(r)s)
		group by gle.voucher_type, gle.voucher_no order by gle.voucher_type""",
		{"r": REF},
	)
	for vt, vn, dr, cr in tf_vouchers:
		print(f"  {vt:<18} {vn:<22} debit {flt(dr):>14,.2f}  credit {flt(cr):>14,.2f}  {'balanced' if abs(flt(dr) - flt(cr)) < 0.005 else 'NOT BALANCED'}")
	return failed

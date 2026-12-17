"""Step 6 checks, read from the database (not from the create script).

Run: bench --site trusfarm.local demo-data check
"""

import frappe
from frappe.utils import flt, getdate, today

from trusfarm_demo.demo.mock_data import CHARGES, ORDERS


def run():
	rows = []
	t = getdate(today())

	def check(name, expected, actual, money=False):
		ok = abs(flt(expected) - flt(actual)) < 0.01 if money else expected == actual
		fmt = (lambda v: f"{flt(v):,.2f}") if money else str
		rows.append((name, fmt(expected), fmt(actual), "PASS" if ok else "FAIL"))

	# open orders: submitted demo Sales Orders whose BRC is not Completed
	orders = frappe.get_all("Sales Order", filters={"docstatus": 1, "company": "TrusFarm"}, fields=["name", "grand_total", "demo_ref"])
	open_orders = []
	for so in orders:
		invoices = frappe.get_all("Sales Invoice Item", filters={"sales_order": so.name, "docstatus": 1}, pluck="parent", distinct=True)
		completed = invoices and all(frappe.db.get_value("BRC Management", {"invoice_no": si, "docstatus": 1}, "status") == "Completed" for si in invoices)
		if not completed:
			open_orders.append(so)
	check("Open orders (count)", 9, len(open_orders))
	check("Open orders without a Demo Ref", "none", ", ".join(o.name for o in open_orders if not o.demo_ref) or "none")
	check("Open orders (USD)", 258320, sum(flt(o.grand_total) for o in open_orders), money=True)

	# export shipments by status
	ships = frappe.get_all("Export Shipment", fields=["name", "status", "demo_ref"])
	check("Export Shipments", 8, len(ships))
	by_status = {s: sum(1 for x in ships if x.status == s) for s in ("Planning", "Loading", "Shipped", "Arrived", "Delivered", "Final Costing")}
	check("By status (Plan/Load/Ship/Arr/Del/Final)", "1/2/2/1/1/1", "/".join(str(v) for v in by_status.values()))

	# receivables (USD: the buyers' receivable account is in USD)
	invoices = frappe.get_all(
		"Sales Invoice", filters={"docstatus": 1, "company": "TrusFarm", "outstanding_amount": [">", 0]}, fields=["name", "demo_ref", "outstanding_amount", "due_date"]
	)
	overdue_si = sum(flt(i.outstanding_amount) for i in invoices if getdate(i.due_date) < t)
	due_si = sum(flt(i.outstanding_amount) for i in invoices if getdate(i.due_date) >= t)
	overdue_adv = 0
	for so in orders:
		invoiced = frappe.db.exists("Sales Invoice Item", {"sales_order": so.name, "docstatus": 1})
		doc = frappe.get_doc("Sales Order", so.name)
		if not invoiced and not flt(doc.advance_paid):
			overdue_adv += sum(flt(r.payment_amount) for r in doc.payment_schedule[:1] if getdate(r.due_date) < t)
	check("Overdue balance (TF-03)", 16492, overdue_si, money=True)
	check("Overdue advance (TF-10)", 7410, overdue_adv, money=True)
	check("TF-03 has the Aflatoxin Certificate, Sent to Buyer", "Sent to Buyer", frappe.db.get_value("Required Document", {"parent": frappe.db.get_value("Export Shipment", {"demo_ref": "TF-03"}), "document_type": "Aflatoxin Certificate"}, "tracker_status"))
	check("TF-02 BRC still Open (not Completed)", True, frappe.db.get_value("BRC Management", {"invoice_no": frappe.db.get_value("Sales Invoice", {"demo_ref": "TF-02"})}, "status") not in (None, "Completed"))
	check("TF-06 and TF-08 status Loading, no SB/BL/vessel", "Loading/Loading", "/".join(str(frappe.db.get_value("Export Shipment", {"demo_ref": r}, "status")) + ("" if not any(frappe.db.get_value("Export Shipment", {"demo_ref": r}, ["shipping_bill_no", "bl_no", "vessel_name"])) else "+docs") for r in ("TF-06", "TF-08")))
	check("TF-08 Draft BL is Draft Received", "Draft Received", frappe.db.get_value("Required Document", {"parent": frappe.db.get_value("Export Shipment", {"demo_ref": "TF-08"}), "document_type": "Draft BL"}, "tracker_status"))
	future = all(getdate(e) > t and getdate(a) > t for e, a in frappe.get_all("Export Shipment", filters={"shipped_on": ["is", "not set"]}, fields=["etd", "eta"], as_list=True))
	check("Not yet sailed: ETD and ETA in the future", True, future)
	check("Overdue total", 23902, overdue_si + overdue_adv, money=True)
	check("Balance due, not overdue (TF-04/05/06/08)", 85365, due_si, money=True)
	check("Due-not-overdue invoices", "TF-04, TF-05, TF-06, TF-08", ", ".join(sorted(i.demo_ref or i.name for i in invoices if getdate(i.due_date) >= t)))

	# RoDTEP still to claim
	account = frappe.db.get_value("Company", "TrusFarm", "meis_receivable_account")
	rodtep = frappe.db.sql("select sum(debit - credit) from `tabGL Entry` where account=%s and is_cancelled=0", account)[0][0]
	check("RoDTEP receivable to claim (INR)", 149733, flt(rodtep), money=True)
	drawback = frappe.db.sql(
		"select sum(debit - credit) from `tabGL Entry` where account=%s and is_cancelled=0", frappe.db.get_value("Company", "TrusFarm", "duty_drawback_receivable_account")
	)[0][0]
	check("Duty drawback booked (rate from Item, blank)", 0, flt(drawback), money=True)

	# late documents, worked out from the rows as of today
	from trusfarm_demo.document_tracker import is_late

	late = []
	for s in ships:
		for r in frappe.get_doc("Export Shipment", s.name).required_documents:
			if is_late(r):
				late.append(f"{s.demo_ref} {r.document_type}")
	check("Late documents", 2, len(late))
	check("Late documents are TF-04's", "TF-04 Certificate of Origin, TF-04 Final BL", ", ".join(sorted(late)))

	# per-order net values
	expected_net = {"TF-02": 343000, "TF-03": 119900, "TF-04": 240200, "TF-05": 292800, "TF-06": 306500, "TF-08": 353400}
	for ref, value in expected_net.items():
		es = frappe.db.get_value("Export Shipment", {"demo_ref": ref}, "net_value_after_charges")
		check(f"{ref} net value after charges", value, flt(es), money=True)
	check("TF-07 has no sales invoice", 0, frappe.db.count("Sales Invoice", {"demo_ref": "TF-07"}))
	check("TF-07 shipment in Planning", "Planning", frappe.db.get_value("Export Shipment", {"demo_ref": "TF-07"}, "status"))
	check("TF-09 goods not received", 0, frappe.db.count("Purchase Receipt", {"demo_ref": "TF-09"}))
	check("TF-10 advance not received", 0.0, flt(frappe.db.get_value("Sales Order", {"demo_ref": "TF-10"}, "advance_paid")))
	receipts = frappe.get_all("Purchase Receipt Item", filters={"parent": ["in", frappe.get_all("Purchase Receipt", filters={"demo_ref": ["is", "set"], "docstatus": 1}, pluck="name")]}, fields=["parent", "batch_no", "quality_inspection"])
	ok = all(r.batch_no and frappe.db.get_value("Batch", r.batch_no, "expiry_date") and frappe.db.get_value("Quality Inspection", r.quality_inspection, ["status", "docstatus"]) == ("Accepted", 1) for r in receipts)
	check("Every receipt: batch, expiry, passed QI", True, ok and len(receipts) == 8)
	check("Sample files attached", 7, frappe.db.count("File", {"attached_to_doctype": "Export Shipment", "file_name": ["like", "%-SAMPLE.pdf"]}))

	# pipeline
	check("TF-11 quotation waiting", "Open", frappe.db.get_value("Quotation", {"demo_ref": "TF-11"}, "status"))
	check("TF-12 opportunity, RFQ, 3 SQ, no quotation", "1/1/3/0", f"{frappe.db.count('Opportunity', {'demo_ref': 'TF-12'})}/{frappe.db.count('Request for Quotation', {'demo_ref': 'TF-12', 'docstatus': 1})}/{frappe.db.count('Supplier Quotation', {'demo_ref': 'TF-12', 'docstatus': 1})}/{frappe.db.count('Quotation', {'demo_ref': 'TF-12'}) + frappe.db.count('Export Costing', {'demo_ref': 'TF-12'})}")
	q13 = frappe.db.get_value("Quotation", {"demo_ref": "TF-13"}, "name")
	check("TF-13 lost, Price too high", "Lost / Price too high", f"{frappe.db.get_value('Quotation', q13, 'status')} / {frappe.db.get_value('Quotation Lost Reason Detail', {'parent': q13}, 'lost_reason')}")
	check("TF-14 RFQ to 3, 2 replied", "3/2", f"{frappe.db.count('Request for Quotation Supplier', {'parent': frappe.db.get_value('Request for Quotation', {'demo_ref': 'TF-14'})})}/{frappe.db.count('Supplier Quotation', {'demo_ref': 'TF-14', 'docstatus': 1})}")
	leads = frappe.get_all("Lead", filters={"demo_ref": "TF-LEADS"}, fields=["status", "country", "industry"])
	check("Open leads (5 countries, 5 industries)", "5/5/5", f"{sum(1 for l in leads if l.status in ('Lead', 'Open'))}/{len({l.country for l in leads})}/{len({l.industry for l in leads})}")

	# ledger and stock
	dr, cr = frappe.db.sql("select sum(debit), sum(credit) from `tabGL Entry` where company='TrusFarm' and is_cancelled=0")[0]
	check("General Ledger balances", True, abs(flt(dr) - flt(cr)) < 0.005)
	unbalanced = frappe.db.sql("select voucher_no from `tabGL Entry` where is_cancelled=0 group by voucher_type, voucher_no having abs(sum(debit) - sum(credit)) > 0.005")
	check("Vouchers that do not balance", 0, len(unbalanced))
	negative = frappe.db.sql("select count(*) from `tabBin` where actual_qty < 0")[0][0] + frappe.db.sql("select count(*) from `tabStock Ledger Entry` where is_cancelled=0 and qty_after_transaction < 0")[0][0]
	check("Negative stock (bins or ledger)", 0, negative)

	width = [max(len(r[i]) for r in rows + [("Check", "Expected", "Actual", "Result")]) for i in range(4)]
	for r in [("Check", "Expected", "Actual", "Result")] + rows:
		print("  ".join(v.ljust(w) for v, w in zip(r, width)))
	failed = sum(1 for r in rows if r[3] == "FAIL")
	print(f"\n{len(rows) - failed} passed, {failed} failed  (GL debit {flt(dr):,.2f} = credit {flt(cr):,.2f})")
	return failed

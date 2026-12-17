"""Step 8 checks: the four dashboards.

1. Every card against the expected number from the step 8 prompt and against its own SQL query,
   written separately from trusfarm_demo.dashboards (no shared code).
2. Every card, chart bar, table row and quick link: its route is resolved the way the desk would
   (list filters, report filters, form name) and must show exactly the count the element claims.

Run: bench --site trusfarm.local execute trusfarm_demo.tests.step8_checks.run
"""

import frappe
from frappe.utils import add_days, flt, getdate, today

from trusfarm_demo.dashboards import BOARDS, get_board
from trusfarm_demo.tests.step4_checks import Checks

# expected numbers from the step 8 prompt (None: no number given, SQL only)
EXPECTED = {
	("owner", "Open Orders"): 258320,
	("owner", "Shipped in Last 30 Days"): 2,
	("owner", "Overdue"): 23902,
	("owner", "Late Documents"): 2,
	("sales", "Open Leads"): 5,
	("sales", "Open Inquiries"): None,
	("sales", "Supplier Replies Pending"): 1,
	("sales", "Quotes Waiting"): None,
	("shipments", "Documents Pending"): None,
	("shipments", "Late Documents"): 2,
	("shipments", "Loading Now"): 2,
	("shipments", "On the Water"): 2,
	("money", "Balance Due"): 85365,
	("money", "Overdue"): 23902,
	("money", "BRC Pending"): 4,
	("money", "RoDTEP to Claim"): 149733,
}

RECEIVED_SQL = "(rd.tracker_status in ('Final Received', 'Sent to Buyer') or (rd.document_type = 'Draft BL' and rd.tracker_status = 'Checked'))"


def sql_value(board, label, t):
	"""The card's figure by a separate query."""
	one = lambda q, *a: flt(frappe.db.sql(q, a)[0][0])
	if label == "Open Orders":
		return one("""select sum(so.grand_total) from `tabSales Order` so where so.docstatus = 1 and not exists (
			select 1 from `tabSales Invoice Item` sii join `tabBRC Management` b on b.invoice_no = sii.parent and b.docstatus < 2 and b.status = 'Completed'
			where sii.sales_order = so.name and sii.docstatus = 1)""")
	if label == "Shipped in Last 30 Days":
		return one("select count(*) from `tabExport Shipment` where shipped_on >= %s", add_days(t, -30))
	if label == "Overdue":
		invoices = one("select sum(outstanding_amount) from `tabSales Invoice` where docstatus = 1 and outstanding_amount > 0 and due_date < %s", t)
		advances = one("""select sum(ps.payment_amount) from `tabSales Order` so join `tabPayment Schedule` ps on ps.parent = so.name and ps.parenttype = 'Sales Order' and ps.idx = 1
			where so.docstatus = 1 and so.advance_paid = 0 and ps.due_date < %s
			and not exists (select 1 from `tabSales Invoice Item` sii where sii.sales_order = so.name and sii.docstatus = 1)""", t)
		return invoices + advances
	if label == "Balance Due":
		return one("select sum(outstanding_amount) from `tabSales Invoice` where docstatus = 1 and outstanding_amount > 0 and due_date >= %s", t)
	if label == "Late Documents":
		return one(f"""select count(*) from `tabRequired Document` rd where rd.parenttype = 'Export Shipment' and rd.is_mandatory = 1
			and not {RECEIVED_SQL} and rd.due_date < %s""", t)
	if label == "Documents Pending":
		return one(f"select count(*) from `tabRequired Document` rd where rd.parenttype = 'Export Shipment' and not {RECEIVED_SQL}")
	if label == "Loading Now":
		return one("select count(*) from `tabExport Shipment` where status = 'Loading'")
	if label == "On the Water":
		return one("select count(*) from `tabExport Shipment` where status = 'Shipped'")
	if label == "Open Leads":
		return one("select count(*) from `tabLead` where status = 'Open'")
	if label == "Open Inquiries":
		return one("select count(*) from `tabOpportunity` where status = 'Open'")
	if label == "Supplier Replies Pending":
		return one("""select count(distinct rs.parent) from `tabRequest for Quotation Supplier` rs join `tabRequest for Quotation` r on r.name = rs.parent
			where r.docstatus = 1 and rs.quote_status = 'Pending'""")
	if label == "Quotes Waiting":
		return one("select count(*) from `tabQuotation` where docstatus = 1 and status in ('Open', 'Replied')")
	if label == "BRC Pending":
		return one("""select count(distinct b.name) from `tabBRC Management` b join `tabSales Invoice Item` sii on sii.parent = b.invoice_no
			join `tabExport Shipment` es on es.sales_order = sii.sales_order
			where b.docstatus < 2 and b.status != 'Completed' and es.shipped_on is not null""")
	if label == "RoDTEP to Claim":
		account = frappe.db.get_value("Company", "TrusFarm", "meis_receivable_account")
		return one("select sum(debit - credit) from `tabGL Entry` where account = %s and is_cancelled = 0", account)
	raise KeyError(label)


def route_count(route):
	"""How many rows the desk shows for this route, or None when it opens one record or a new form."""
	view, target = route[0], route[1]
	filters = route[2] if len(route) > 2 else None
	if view == "List":
		return len(frappe.get_list(target, filters=filters or {}, pluck="name", limit_page_length=0))
	if view == "query-report":
		# the same call the report page makes
		from frappe.desk.query_report import run as run_report

		return len([r for r in run_report(target, filters=filters or {}, ignore_prepared_report=True)["result"] if isinstance(r, dict)])
	if view == "Form":
		return 1 if frappe.db.exists(target, filters) else 0
	if view == "New":
		return 1 if frappe.db.exists("DocType", target) else 0
	raise ValueError(route)


def run():
	c = Checks()
	t = getdate(today())
	cards = []
	for board, title in BOARDS.items():
		d = get_board(board)
		for card in d["cards"]:
			expected = EXPECTED.get((board, card["label"]), "missing")
			sql = sql_value(board, card["label"], t)
			cards.append((title, card["label"], expected, sql, card["value"]))
			c.true(f"{title} · {card['label']}: card = SQL", abs(flt(card["value"]) - sql) < 0.01, f"card {card['value']}, SQL {sql}")
			if expected is not None:
				c.true(f"{title} · {card['label']}: card = expected", abs(flt(card["value"]) - flt(expected)) < 0.01, f"card {card['value']}, expected {expected}")
			c.eq(f"{title} · {card['label']}: click opens {card['count']}", route_count(card["route"]), card["count"])
		for chart in d.get("charts", []):
			for r in chart["rows"]:
				c.eq(f"{title} · {chart['title']} · {r['label']}: click opens {r['count']}", route_count(r["route"]), r["count"])
		for table in d.get("tables", []):
			for r in table["rows"]:
				c.eq(f"{title} · {table['title']} · {r['cells'][0][:40]}: opens record", route_count(r["route"]), 1)
		for s in d.get("shortcuts", []):
			c.true(f"{title} · quick link {s['label']}", route_count(s["route"]) is not None and (s["route"][0] != "New" or route_count(s["route"]) == 1), str(s["route"]))
		c.true(f"{title}: at most 4 cards", len(d["cards"]) <= 4, len(d["cards"]))

	print("\nCARDS")
	print(f"{'Dashboard':26} {'Card':26} {'Expected':>12} {'SQL':>12} {'Card':>12}")
	for title, label, expected, sql, value in cards:
		print(f"{title:26} {label:26} {'' if expected is None else f'{flt(expected):,.0f}':>12} {sql:>12,.0f} {flt(value):>12,.0f}")
	print()
	return c.report()

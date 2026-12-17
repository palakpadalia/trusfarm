"""Data for the four TrusFarm dashboards (step 8): Owner, Sales and Sourcing, Documents and
Shipments, Money.

Every figure is worked out here from submitted documents with the shared rules in
trusfarm_demo.export_rules (the same ones behind the Order Status, GST 90-Day Tracker and Documents
Due reports); no number is typed in. Each card, chart bar and table row carries a `route` that opens
exactly the records it counts, and `count`, the number of rows that route shows, for the checks.

Money is kept in its own currency: buyer amounts in USD, RoDTEP and purchase values in INR. The two
are never added together.

Routes: ["List", doctype, filters], ["query-report", report, filters], ["Form", doctype, name],
["New", doctype].
"""

import frappe
from frappe.utils import add_days, date_diff, flt, formatdate, getdate, today

from trusfarm_demo import export_rules

RED, AMBER, GREEN = export_rules.RED, export_rules.AMBER, export_rules.GREEN

# Export Shipment status in plain words, in the order goods move
SHIPMENT_STAGES = [
	("Planning", "Booked"),
	("Loading", "Loading"),
	("Shipped", "On the water"),
	("Arrived", "Arrived"),
	("Delivered", "Delivered"),
	("Final Costing", "Closed"),
]
QUOTE_GROUPS = [("Won", ["Ordered", "Partially Ordered"]), ("Waiting", ["Open", "Replied"]), ("Lost", ["Lost", "Expired"])]

BOARDS = {
	"owner": "TrusFarm Owner",
	"sales": "Sales and Sourcing",
	"shipments": "Documents and Shipments",
	"money": "Money",
}


@frappe.whitelist()
def get_board(board):
	if board not in BOARDS:
		frappe.throw(frappe._("Unknown dashboard"))
	frappe.has_permission("Sales Order", "read", throw=True)
	ctx = Context()
	data = {"owner": owner, "sales": sales, "shipments": shipments_board, "money": money}[board](ctx)
	data.update({"board": board, "title": BOARDS[board], "company": ctx.company, "as_of": str(ctx.today)})
	return data


class Context:
	"""Rows read once per request and shared by the cards and charts of one dashboard."""

	def __init__(self):
		self.today = getdate(today())
		self.company = frappe.db.get_single_value("Global Defaults", "default_company") or "TrusFarm"
		self._orders = self._docs = self._gst = None

	@property
	def orders(self):
		if self._orders is None:
			self._orders = export_rules.order_rows(self.today)
		return self._orders

	@property
	def docs(self):
		if self._docs is None:
			self._docs = export_rules.document_rows(self.today)
		return self._docs

	@property
	def gst(self):
		if self._gst is None:
			self._gst = export_rules.gst_rows(self.today)
		return self._gst


# --- small builders --------------------------------------------------------------------------------


def names_route(doctype, names):
	return ["List", doctype, {"name": ["in", sorted(names) or [""]]}]


def card(label, value, kind, help_text, route, count, tone=None):
	"""kind: usd | inr | count. tone: red (late/overdue, always with words) | amber (warning)."""
	return {"label": label, "value": value, "kind": kind, "help": help_text, "route": route, "count": count, "tone": tone}


def bar(label, value, route, count, tone=None, note=None, sub=None):
	return {"label": label, "value": value, "route": route, "count": count, "tone": tone, "note": note, "sub": sub}


def usd_text(value):
	return f"USD {flt(value):,.0f}"


def inr_text(value):
	from frappe.utils import fmt_money

	return f"INR {fmt_money(flt(value), precision=0, currency='INR').replace('₹', '').strip()}"


# --- shared figures (each used by one or more dashboards) ------------------------------------------


def open_orders(ctx):
	"""Submitted Sales Orders whose BRC is not Completed: money for them is still in play."""
	rows = [o for o in ctx.orders if o.money != "BRC Closed"]
	return card(
		"Open Orders", sum(o.value for o in rows), "usd", "Confirmed orders until the bank certifies the money (BRC Completed).",
		names_route("Sales Order", [o.sales_order for o in rows]), len(rows),
	)


def overdue(ctx):
	rows = [o for o in ctx.orders if o.money == "Overdue"]
	return card(
		"Overdue", sum(o.money_due for o in rows), "usd", "Late advances and late balances.",
		["query-report", "Order Status", {"money": "Overdue"}], len(rows), tone=RED if rows else None,
	)


def balance_due(ctx):
	rows = [o for o in ctx.orders if o.money == "Balance Due"]
	return card(
		"Balance Due", sum(o.money_due for o in rows), "usd", "Invoiced, due later. Overdue money is not included.",
		["query-report", "Order Status", {"money": "Balance Due"}], len(rows),
	)


def late_documents(ctx):
	rows = [d for d in ctx.docs if d.is_late]
	return card(
		"Late Documents", len(rows), "count", "Required documents past their due date and not yet received.",
		["query-report", "Documents Due", {"only_late": 1}], len(rows), tone=RED if rows else None,
	)


def shipments(ctx, status):
	return frappe.get_all("Export Shipment", filters={"status": status}, pluck="name")


def shipment_status_chart(ctx):
	rows = []
	for status, label in SHIPMENT_STAGES:
		names = shipments(ctx, status)
		rows.append(bar(label, len(names), ["List", "Export Shipment", {"status": status}], len(names), sub=status if label != status else None))
	return {"title": "Shipments by status", "type": "columns", "unit": "count", "rows": rows,
		"note": "Booked → Loading → On the water → Arrived → Delivered → Closed"}


def gst_attention(ctx):
	return [g for g in ctx.gst if g.status == "Not Exported" and g.color != GREEN]


# --- 1. Owner -----------------------------------------------------------------------------------------


def owner(ctx):
	shipped = frappe.get_all("Export Shipment", filters={"shipped_on": [">=", str(add_days(ctx.today, -30))]}, pluck="name")
	cards = [
		open_orders(ctx),
		card("Shipped in Last 30 Days", len(shipped), "count", "Containers that sailed in the last 30 days.",
			["List", "Export Shipment", {"shipped_on": [">=", str(add_days(ctx.today, -30))]}], len(shipped)),
		overdue(ctx),
		late_documents(ctx),
	]
	return {
		"cards": cards,
		"charts": [shipment_status_chart(ctx), net_value_chart(ctx), product_chart(ctx)],
		"tables": [needs_attention(ctx)],
		"layout": [["charts", 0, 1], ["tables", 0, "charts", 2]],
	}


def net_value_chart(ctx):
	limit = export_rules.settings().low_margin_percent
	rows = []
	for es in frappe.get_all(
		"Export Shipment",
		filters={"total_sales_value": [">", 0]},
		fields=["name", "demo_ref", "customer_name", "total_sales_value", "net_value_after_charges"],
		order_by="name",
	):
		margin = flt(es.net_value_after_charges) / flt(es.total_sales_value) * 100
		low = margin < limit
		rows.append(bar(
			es.demo_ref or es.name, flt(es.net_value_after_charges), ["List", "Export Shipment", {"name": es.name}], 1,
			tone=RED if low else None, note="Low margin" if low else None, sub=f"{margin:.1f}% margin",
		))
	return {"title": "Net value by shipment", "type": "columns", "unit": "inr", "rows": rows,
		"note": f"After purchase, transport, CHA, freight and insurance. Red: margin under {limit:g}% (TrusFarm Export Settings)."}


def product_chart(ctx):
	lines = frappe.db.sql(
		"""select soi.item_name, soi.parent, soi.stock_qty, soi.stock_uom from `tabSales Order Item` soi
		join `tabSales Order` so on so.name = soi.parent where so.docstatus = 1""",
		as_dict=True,
	)
	per = {}
	for line in lines:
		row = per.setdefault(line.item_name, {"qty": 0, "orders": set(), "uom": line.stock_uom})
		row["qty"] += flt(line.stock_qty)
		row["orders"].add(line.parent)
	rows = [bar(item, round(r["qty"], 2), names_route("Sales Order", r["orders"]), len(r["orders"]), sub=f"{len(r['orders'])} order(s)")
		for item, r in sorted(per.items(), key=lambda x: -x[1]["qty"])]
	return {"title": "MT ordered by product", "type": "hbars", "unit": "mt", "rows": rows, "note": "All confirmed orders."}


def needs_attention(ctx, limit=6):
	items = []
	for d in ctx.docs:
		if d.is_late:
			items.append((0, -d.days_late, {
				"cells": [f"{d.document_type} for {d.export_shipment}", d.customer_name, f"Late {d.days_late} day(s)", d.responsible_party or ""],
				"tone": RED, "flag": 2, "route": ["Form", "Export Shipment", d.export_shipment]}))
	for o in ctx.orders:
		if o.money == "Overdue":
			days = date_diff(ctx.today, o.money_due_date) if o.money_due_date else 0
			target = ["Form", "Sales Invoice", o.sales_invoice] if o.sales_invoice else ["Form", "Sales Order", o.sales_order]
			what = "Balance" if o.sales_invoice else "Advance"
			items.append((0, -days, {
				"cells": [f"{what} {usd_text(o.money_due)} not received", o.customer_name, f"Overdue {days} day(s)", o.sales_order],
				"tone": RED, "flag": 2, "route": target}))
	for g in gst_attention(ctx):
		late = g.days_left < 0
		items.append((0 if late else 1, g.days_left, {
			"cells": [f"Export goods of {g.purchase_invoice} (0.1% GST)", g.supplier_name,
				f"Late {-g.days_left} day(s)" if late else f"{g.days_left} day(s) left", formatdate(g.last_export_date, "dd MMM")],
			"tone": RED if late else AMBER, "flag": 2, "route": ["Form", "Purchase Invoice", g.purchase_invoice]}))
	items.sort(key=lambda x: (x[0], x[1]))
	rows = [i[2] for i in items[:limit]]
	return {"title": "Needs attention today", "columns": ["What", "Who", "When", "Ref"], "rows": rows,
		"empty": "Nothing needs attention today."}


# --- 2. Sales and Sourcing -----------------------------------------------------------------------------


def sales(ctx):
	leads = frappe.get_all("Lead", filters={"status": "Open"}, pluck="name")
	inquiries = frappe.get_all("Opportunity", filters={"status": "Open"}, pluck="name")
	pending = frappe.db.sql(
		"""select rfq.name, rs.supplier from `tabRequest for Quotation Supplier` rs
		join `tabRequest for Quotation` rfq on rfq.name = rs.parent
		where rfq.docstatus = 1 and rs.quote_status = 'Pending'""",
		as_dict=True,
	)
	waiting_status = dict(QUOTE_GROUPS)["Waiting"]
	quotes = frappe.get_all("Quotation", filters={"docstatus": 1, "status": ["in", waiting_status]}, pluck="name")
	cards = [
		card("Open Leads", len(leads), "count", "New enquiries not yet contacted or qualified.", ["List", "Lead", {"status": "Open"}], len(leads)),
		card("Open Inquiries", len(inquiries), "count", "Buyer enquiries being costed and quoted.", ["List", "Opportunity", {"status": "Open"}], len(inquiries)),
		card("Supplier Replies Pending", len(pending), "count", "Suppliers asked for a price who have not replied.",
			names_route("Request for Quotation", {p.name for p in pending}), len({p.name for p in pending}), tone=AMBER if pending else None),
		card("Quotes Waiting", len(quotes), "count", "Quotations sent, waiting for the buyer's answer.",
			["List", "Quotation", {"docstatus": 1, "status": ["in", waiting_status]}], len(quotes)),
	]
	return {
		"cards": cards,
		"charts": [quote_chart(ctx), buyer_chart(ctx)],
		"shortcuts": [
			{"label": "New Lead", "route": ["New", "Lead"]},
			{"label": "New Opportunity", "route": ["New", "Opportunity"]},
			{"label": "Request for Quotation", "route": ["List", "Request for Quotation", {}]},
			{"label": "Supplier Quotation Comparison", "route": ["query-report", "Supplier Quotation Comparison Exim", {}]},
			{"label": "Export Costing", "route": ["List", "Export Costing", {}]},
		],
		"layout": [["charts", 0, 1]],
	}


def quote_chart(ctx):
	rows = []
	for label, statuses in QUOTE_GROUPS:
		names = frappe.get_all("Quotation", filters={"docstatus": 1, "status": ["in", statuses]}, pluck="name")
		rows.append(bar(label, len(names), ["List", "Quotation", {"docstatus": 1, "status": ["in", statuses]}], len(names),
			tone=GREEN if label == "Won" else AMBER if label == "Waiting" else None, sub=", ".join(statuses)))
	return {"title": "Quotations won, waiting and lost", "type": "donut", "unit": "count", "rows": rows}


def buyer_chart(ctx):
	per = {}
	for so in frappe.get_all("Sales Order", filters={"docstatus": 1}, fields=["name", "customer", "customer_name", "grand_total", "currency"]):
		row = per.setdefault(so.customer, {"name": so.customer_name, "value": 0, "orders": [], "currency": so.currency})
		row["value"] += flt(so.grand_total)
		row["orders"].append(so.name)
	rows = [bar(r["name"], r["value"], ["List", "Sales Order", {"docstatus": 1, "customer": c}], len(r["orders"]), sub=f"{len(r['orders'])} order(s)")
		for c, r in sorted(per.items(), key=lambda x: -x[1]["value"])]
	return {"title": "Order value by buyer", "type": "hbars", "unit": "usd", "rows": rows, "note": "All confirmed orders, in USD."}


# --- 3. Documents and Shipments ------------------------------------------------------------------------


def shipments_board(ctx):
	loading = shipments(ctx, "Loading")
	water = shipments(ctx, "Shipped")
	cards = [
		card("Documents Pending", len(ctx.docs), "count", "Required documents not yet received, late ones included.",
			["query-report", "Documents Due", {}], len(ctx.docs)),
		late_documents(ctx),
		card("Loading Now", len(loading), "count", "Containers being stuffed and sealed.", ["List", "Export Shipment", {"status": "Loading"}], len(loading)),
		card("On the Water", len(water), "count", "Shipped but not arrived.", ["List", "Export Shipment", {"status": "Shipped"}], len(water)),
	]
	return {
		"cards": cards,
		"charts": [party_chart(ctx), shipment_status_chart(ctx)],
		"tables": [documents_week(ctx), sailings(ctx)],
		"shortcuts": [
			{"label": "Order Status", "route": ["query-report", "Order Status", {}]},
			{"label": "Documents Due", "route": ["query-report", "Documents Due", {}]},
			{"label": "Export Shipment", "route": ["List", "Export Shipment", {}]},
			{"label": "Container Loading Sheet", "route": ["List", "Container Loading Sheet", {}]},
		],
		"layout": [["charts", 0, 1], ["tables", 0, 1]],
	}


def party_chart(ctx):
	per = {}
	for d in ctx.docs:
		row = per.setdefault(d.responsible_party or "Not set", {"count": 0, "late": 0})
		row["count"] += 1
		row["late"] += 1 if d.is_late else 0
	rows = [bar(p, r["count"], ["query-report", "Documents Due", {"responsible_party": p}], r["count"],
		tone=RED if r["late"] else None, note=f"{r['late']} late" if r["late"] else None)
		for p, r in sorted(per.items(), key=lambda x: -x[1]["count"])]
	return {"title": "Pending documents by responsible party", "type": "hbars", "unit": "count", "rows": rows,
		"note": "Red: this party has a late document."}


def documents_week(ctx):
	end = add_days(ctx.today, 7)
	rows = []
	for d in ctx.docs:
		if d.is_late or (d.due_date and getdate(d.due_date) <= end):
			when = f"Late {d.days_late} day(s)" if d.is_late else f"Due {formatdate(d.due_date, 'dd MMM')}"
			rows.append({"cells": [d.document_type, f"{d.export_shipment} · {d.customer_name}", d.responsible_party or "", when],
				"tone": RED if d.is_late else None, "flag": 3, "route": ["Form", "Export Shipment", d.export_shipment]})
	return {"title": "Documents due in the next 7 days, and late ones", "columns": ["Document", "Shipment", "From", "When"],
		"rows": rows, "empty": "No document due in the next 7 days."}


def sailings(ctx):
	rows = []
	for es in frappe.get_all(
		"Export Shipment",
		filters={"status": ["in", ["Planning", "Loading", "Shipped"]]},
		fields=["name", "customer_name", "status", "etd", "eta", "port_of_loading", "port_of_discharge", "vessel_name"],
	):
		if es.status == "Shipped":
			event, date = "Arrives", es.eta
		else:
			event, date = "Sails", es.etd
		late = bool(date and getdate(date) < ctx.today)
		label = dict(SHIPMENT_STAGES)[es.status]
		rows.append((getdate(date) if date else getdate("2999-12-31"), {
			"cells": [f"{event} {formatdate(date, 'dd MMM')}" + (" (late)" if late else ""), f"{es.name} · {es.customer_name}",
				f"{es.port_of_loading or ''} → {es.port_of_discharge or ''}", label],
			"tone": RED if late else None, "flag": 0, "route": ["Form", "Export Shipment", es.name]}))
	rows.sort(key=lambda r: r[0])
	return {"title": "Next sailings and arrivals", "columns": ["When", "Shipment", "Route", "Status"], "rows": [r[1] for r in rows],
		"empty": "No shipment is booked or on the water."}


# --- 4. Money ------------------------------------------------------------------------------------------


def money(ctx):
	return {
		"cards": [balance_due(ctx), overdue(ctx), brc_pending(ctx), rodtep(ctx)],
		"charts": [due_week_chart(ctx), overdue_buyer_chart(ctx)],
		"tables": [overdue_table(ctx), gst_table(ctx)],
		"shortcuts": [
			{"label": "Payment Entry", "route": ["List", "Payment Entry", {}]},
			{"label": "BRC Management", "route": ["List", "BRC Management", {}]},
			{"label": "RoDTEP Claim", "route": ["List", "Rodtep Claim", {}]},
			{"label": "GST 90-Day Tracker", "route": ["query-report", "GST 90-Day Tracker", {}]},
		],
		"layout": [["charts", 0, 1], ["tables", 0, 1]],
	}


def brc_pending(ctx):
	names = []
	for es in frappe.get_all("Export Shipment", filters={"shipped_on": ["is", "set"]}, fields=["sales_order"]):
		for si in export_rules.invoices_for_order(es.sales_order):
			brc = frappe.db.get_value("BRC Management", {"invoice_no": si.name, "docstatus": ["<", 2]}, ["name", "status"], as_dict=True)
			if brc and brc.status != "Completed":
				names.append(brc.name)
	return card("BRC Pending", len(names), "count", "Shipped, but the bank has not certified the full payment yet.",
		names_route("BRC Management", names), len(names), tone=AMBER if names else None)


def rodtep(ctx):
	invoices = frappe.get_all("Sales Invoice", filters={"docstatus": 1}, fields=["name"])
	child = frappe.get_meta("Rodtep Claim").get_field("rodtep_details").options
	claimed = set(frappe.get_all(child, filters={"docstatus": 1}, pluck="je_no"))
	jes = [j for j in frappe.get_all("Journal Entry", filters={"voucher_type": "RODTEP Entry", "docstatus": 1,
		"cheque_no": ["in", [i.name for i in invoices] or [""]]}, fields=["name", "total_debit"]) if j.name not in claimed]
	total = export_rules.unclaimed_rodtep(invoices)
	return card("RoDTEP to Claim", total, "inr", "Export benefit booked on invoices, not yet in a submitted claim.",
		names_route("Journal Entry", [j.name for j in jes]), len(jes))


def due_week_chart(ctx):
	"""Money still to come from buyers (advances and balances), by the week it falls due."""
	week0 = ctx.today - __import__("datetime").timedelta(days=ctx.today.weekday())
	buckets = {}
	for o in ctx.orders:
		if o.money not in ("Advance Due", "Balance Due", "Overdue") or not o.money_due:
			continue
		due = getdate(o.money_due_date) if o.money_due_date else None
		if o.money == "Overdue":
			key, label, tone = (0, None), "Overdue", RED
		else:
			week = date_diff(due, week0) // 7 if due else 99
			key = (1, week)
			label = "This week" if week == 0 else "Next week" if week == 1 else f"Week of {formatdate(add_days(week0, 7 * week), 'dd MMM')}"
			tone = None
		row = buckets.setdefault(key, {"label": label, "value": 0, "orders": [], "tone": tone})
		row["value"] += o.money_due
		row["orders"].append(o.sales_order)
	rows = [bar(r["label"], r["value"], names_route("Sales Order", r["orders"]), len(r["orders"]), tone=r["tone"],
		note="Late, collect now" if r["tone"] == RED else None, sub=f"{len(r['orders'])} order(s)")
		for _, r in sorted(buckets.items())]
	return {"title": "Money to receive by due week", "type": "columns", "unit": "usd", "rows": rows,
		"note": "Advances and balances still to come, in USD. Weeks start on Monday."}


def overdue_buyer_chart(ctx):
	per = {}
	for o in ctx.orders:
		if o.money == "Overdue":
			row = per.setdefault(o.customer, {"name": o.customer_name, "value": 0, "orders": []})
			row["value"] += o.money_due
			row["orders"].append(o.sales_order)
	rows = [bar(r["name"], r["value"], names_route("Sales Order", r["orders"]), len(r["orders"]), tone=RED, note="Overdue",
		sub=f"{len(r['orders'])} order(s)") for _, r in sorted(per.items(), key=lambda x: -x[1]["value"])]
	return {"title": "Overdue by buyer", "type": "hbars", "unit": "usd", "rows": rows, "empty": "No buyer is overdue."}


def overdue_table(ctx):
	rows = []
	for o in sorted([o for o in ctx.orders if o.money == "Overdue"], key=lambda o: getdate(o.money_due_date)):
		days = date_diff(ctx.today, o.money_due_date)
		what = "Balance" if o.sales_invoice else "Advance"
		rows.append({"cells": [o.customer_name, f"{what} · {o.sales_order}", usd_text(o.money_due), f"Overdue {days} day(s)"], "tone": RED, "flag": 3,
			"route": ["Form", "Sales Invoice", o.sales_invoice] if o.sales_invoice else ["Form", "Sales Order", o.sales_order]})
	return {"title": "Overdue payments", "columns": ["Buyer", "For", "Amount", "Late"], "rows": rows, "empty": "No payment is overdue."}


def gst_table(ctx):
	rows = []
	for g in gst_attention(ctx):
		late = g.days_left < 0
		rows.append({"cells": [g.purchase_invoice, g.supplier_name, inr_text(g.goods_value),
			f"Late {-g.days_left} day(s)" if late else f"{g.days_left} day(s) left"], "tone": RED if late else AMBER, "flag": 3,
			"route": ["Form", "Purchase Invoice", g.purchase_invoice]})
	return {"title": "GST 90-day warnings", "columns": ["Purchase invoice", "Supplier", "Goods value", "Export by"], "rows": rows,
		"empty": "Every 0.1% purchase is exported or has time left."}

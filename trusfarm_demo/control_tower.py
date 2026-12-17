"""Live data for the TrusFarm Control Tower page (and the dashboards that follow it).

Every number is read from submitted documents and the General Ledger of the company, using the same
rules as the Order Status, GST 90-Day Tracker and Documents Due reports (trusfarm_demo.export_rules),
so the page and the reports always agree. Amounts are in rupees; keys ending in `_l` are in lakh.

`route` on any item is where a click goes in ERPNext: ["List", doctype, filters],
["query-report", report name, filters] or ["Form", doctype, name].
"""

import frappe
from frappe.utils import add_days, add_months, cint, date_diff, flt, formatdate, get_first_day, get_last_day, getdate, today

from trusfarm_demo import export_rules

L = 100000  # one lakh


def lakh(value):
	return round(flt(value) / L, 2)


def pct_change(now, before):
	if not before:
		return None
	return round((flt(now) - flt(before)) / abs(flt(before)) * 100, 1)


def company():
	return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company") or "TrusFarm"


def fiscal_year_start(on_date):
	"""Indian financial year: 1 April."""
	return getdate(f"{on_date.year if on_date.month >= 4 else on_date.year - 1}-04-01")


def gl_balance(company, account_filter, on_date):
	"""Debit minus credit up to on_date for accounts matching account_filter (a dict on Account)."""
	accounts = frappe.get_all("Account", filters={"company": company, "is_group": 0, **account_filter}, pluck="name")
	if not accounts:
		return 0, []
	rows = frappe.db.sql(
		"""select account, sum(debit - credit) from `tabGL Entry`
		where company = %s and is_cancelled = 0 and posting_date <= %s and account in %s group by account""",
		(company, on_date, accounts),
	)
	per = {a: flt(v) for a, v in rows}
	return sum(per.values()), [(a, per.get(a, 0)) for a in accounts]


@frappe.whitelist()
def get_data():
	frappe.has_permission("Sales Invoice", "read", throw=True)
	comp = company()
	t = getdate(today())
	cfg = export_rules.settings()
	orders = export_rules.order_rows(t)
	docs = export_rules.document_rows(t)
	gst = export_rules.gst_rows(t)
	invoices = open_invoices(comp)

	data = {
		"company": comp,
		"as_of": str(t),
				"kpis": [
			sales_kpi(comp, t),
			cash_kpi(comp, t),
			receivable_kpi(comp, t, invoices),
			payable_kpi(comp, t),
			margin_kpi(t),
			days_to_paid_kpi(comp, t),
		],
		"sales_trend": sales_trend(comp, t),
		"actions": actions(orders, docs, gst, cfg, t),
		"receivables": receivables(invoices, t),
		"cash_plan": cash_plan(comp, t, invoices, orders),
		"gst": gst_card(comp, t),
		"realisation": realisation(invoices, cfg, t),
		"govt_money": govt_money(comp, cfg, t),
		"shipments": shipments(t),
		"funnel": funnel(t),
		"stock": stock(comp),
		"stock_value": stock_value(comp),
		"markets": markets(comp, t),
	}
	data["health"] = health(data, orders, docs, gst)
	return data


# --- KPIs ---------------------------------------------------------------------------------------------


def invoice_total(comp, start, end):
	return flt(
		frappe.db.sql(
			"""select sum(base_grand_total) from `tabSales Invoice`
			where company = %s and docstatus = 1 and posting_date between %s and %s""",
			(comp, start, end),
		)[0][0]
	)


def sales_kpi(comp, t):
	start, prev_start = get_first_day(t), get_first_day(add_months(t, -1))
	now = invoice_total(comp, start, t)
	before = invoice_total(comp, prev_start, get_last_day(prev_start))
	rows = frappe.db.sql(
		"""select posting_date, name, customer_name, base_grand_total from `tabSales Invoice`
		where company = %s and docstatus = 1 and posting_date between %s and %s order by posting_date desc""",
		(comp, start, t),
	)
	return {
		"key": "sales", "label": "Sales this month", "value": now,
		"line": f"Was {inr(before)} last month" if before else "No sales last month",
		"change": pct_change(now, before), "good_when": "up",
		"route": ["List", "Sales Invoice", {"docstatus": 1, "posting_date": [">=", str(start)]}],
		"rows_title": "Invoices this month", "columns": ["Date", "Invoice", "Customer", "Amount"],
		"rows": [[formatdate(d, "dd MMM"), n, c, flt(v)] for d, n, c, v in rows],
	}


def cash_kpi(comp, t):
	now, per = gl_balance(comp, {"account_type": ["in", ["Bank", "Cash"]]}, t)
	before, _ = gl_balance(comp, {"account_type": ["in", ["Bank", "Cash"]]}, add_days(t, -30))
	rows = []
	for account, balance in per:
		currency = frappe.db.get_value("Account", account, "account_currency")
		if currency != frappe.get_cached_value("Company", comp, "default_currency"):
			own = frappe.db.sql(
				"select sum(debit_in_account_currency - credit_in_account_currency) from `tabGL Entry` where account = %s and is_cancelled = 0",
				account,
			)[0][0]
			label = f"{account} ({currency} {flt(own):,.0f})"
		else:
			label = account
		if balance:
			rows.append([label, currency, balance])
	return {
		"key": "cash", "label": "Cash in bank", "value": now,
		"line": f"Was {inr(before)} 30 days ago", "change": pct_change(now, before), "good_when": "up",
		"route": ["query-report", "General Ledger", {"company": comp}],
		"rows_title": "Bank balances today", "columns": ["Bank account", "Currency", "Balance (INR)"], "rows": rows,
	}


def open_invoices(comp):
	"""Submitted sales invoices with money still to come, in rupees."""
	rows = frappe.db.sql(
		"""select si.name, si.customer, si.customer_name, si.posting_date, si.due_date, si.currency,
			si.outstanding_amount, si.conversion_rate, si.shipping_bill_date
		from `tabSales Invoice` si where si.company = %s and si.docstatus = 1 and si.outstanding_amount > 0""",
		comp,
		as_dict=True,
	)
	for r in rows:
		r.base_outstanding = flt(r.outstanding_amount) * flt(r.conversion_rate or 1)
		so = frappe.db.get_value("Sales Invoice Item", {"parent": r.name}, "sales_order")
		r.shipped_on = frappe.db.get_value("Export Shipment", {"sales_order": so}, "shipped_on") if so else None
	return rows


def receivable_kpi(comp, t, invoices):
	now, _ = gl_balance(comp, {"account_type": "Receivable"}, t)
	before, _ = gl_balance(comp, {"account_type": "Receivable"}, add_days(t, -30))
	late = sum(r.base_outstanding for r in invoices if getdate(r.due_date) < t)
	return {
		"key": "receivable", "label": "Customers owe us", "value": now,
		"line": f"{inr(late)} is past the due date" if late else "Nothing past the due date",
		"tone": "warn" if late else None, "change": pct_change(now, before), "good_when": "down",
		"route": ["query-report", "Accounts Receivable", {"company": comp}],
	}


def payable_kpi(comp, t):
	now, _ = gl_balance(comp, {"account_type": "Payable"}, t)
	before, _ = gl_balance(comp, {"account_type": "Payable"}, add_days(t, -30))
	due = frappe.db.sql(
		"""select due_date, supplier_name, outstanding_amount from `tabPurchase Invoice`
		where company = %s and docstatus = 1 and outstanding_amount > 0 and due_date <= %s order by due_date""",
		(comp, add_days(t, 7)),
	)
	week = sum(flt(v) for *_, v in due)
	return {
		"key": "payable", "label": "We owe suppliers", "value": -now,
		"line": f"{inr(week)} to pay by {formatdate(add_days(t, 7), 'dd MMM')}" if week else "Nothing due this week",
		"change": pct_change(-now, -before), "good_when": "down",
		"route": ["query-report", "Accounts Payable", {"company": comp}],
		"rows_title": "Supplier invoices due by next week", "columns": ["Due", "Supplier", "Amount"],
		"rows": [[formatdate(d, "dd MMM"), s, flt(v)] for d, s, v in due],
	}


def shipment_margin(start, end):
	rows = frappe.db.sql(
		"""select es.name, esi.item_name, es.total_sales_value, es.net_value_after_charges
		from `tabExport Shipment` es left join `tabExport Shipment Item` esi on esi.parent = es.name and esi.idx = 1
		where es.shipped_on between %s and %s""",
		(start, end),
		as_dict=True,
	)
	sales = sum(flt(r.total_sales_value) for r in rows)
	net = sum(flt(r.net_value_after_charges) for r in rows)
	return rows, sales, (net / sales * 100 if sales else None)


def margin_kpi(t):
	rows, sales, margin = shipment_margin(add_days(t, -90), t)
	_, _, before = shipment_margin(add_days(t, -180), add_days(t, -91))
	by_item = {}
	for r in rows:
		s, n = by_item.get(r.item_name, (0, 0))
		by_item[r.item_name] = (s + flt(r.total_sales_value), n + flt(r.net_value_after_charges))
	return {
		"key": "margin", "label": "Profit margin", "value_text": f"{margin:.1f}%" if margin is not None else "—",
		"line": (f"Shipments of the last 90 days; was {before:.1f}% before" if before is not None else "Shipments of the last 90 days"),
		"change": round(margin - before, 1) if margin is not None and before is not None else None, "change_unit": "pts", "good_when": "up",
		"route": ["List", "Export Shipment", {"shipped_on": [">=", str(add_days(t, -90))]}],
		"rows_title": "Margin by product, shipments of the last 90 days", "columns": ["Product", "Sales", "Margin"],
		"rows": [[item, s, f"{n / s * 100:.1f}%" if s else "—"] for item, (s, n) in sorted(by_item.items(), key=lambda x: -x[1][0])],
	}


def days_to_paid_kpi(comp, t):
	"""Average days from invoice to full payment, invoices paid in the last 180 days."""
	paid = frappe.db.sql(
		"""select si.name, si.customer_name, si.posting_date, max(ple.posting_date) as paid_on
		from `tabSales Invoice` si join `tabPayment Ledger Entry` ple
			on ple.against_voucher_no = si.name and ple.voucher_type = 'Payment Entry' and ple.delinked = 0
		where si.company = %s and si.docstatus = 1 and si.outstanding_amount <= 0
		group by si.name having paid_on >= %s""",
		(comp, add_days(t, -180)),
		as_dict=True,
	)
	days = [max(date_diff(r.paid_on, r.posting_date), 0) for r in paid]
	avg = round(sum(days) / len(days)) if days else None
	by_customer = {}
	for r, d in zip(paid, days):
		by_customer.setdefault(r.customer_name, []).append(d)
	return {
		"key": "dso", "label": "Days to get paid", "value_text": f"{avg} days" if avg is not None else "—",
		"line": f"Average of {len(days)} invoice(s) paid in the last 6 months" if days else "No invoice fully paid in the last 6 months",
		"change": None, "change_unit": "days", "good_when": "down",
		"route": ["query-report", "Accounts Receivable", {"company": comp}],
		"rows_title": "Average days from invoice to payment, by customer", "columns": ["Customer", "Payment terms", "Actually pays in"],
		"rows": [[c, "30% advance, 70% against BL", f"{round(sum(v) / len(v))} days"] for c, v in by_customer.items()],
	}


# --- trend and lists ----------------------------------------------------------------------------------


def month_sums(sql, comp, start, end):
	return {(y, m): flt(v) for y, m, v in frappe.db.sql(sql, (comp, start, end))}


def sales_trend(comp, t):
	fy = fiscal_year_start(t)
	months = [add_months(fy, i) for i in range(12)]
	sales_sql = """select year(posting_date), month(posting_date), sum(base_grand_total) from `tabSales Invoice`
		where company = %s and docstatus = 1 and posting_date between %s and %s group by 1, 2"""
	purchase_sql = """select year(posting_date), month(posting_date), sum(base_net_total) from `tabPurchase Invoice`
		where company = %s and docstatus = 1 and posting_date between %s and %s group by 1, 2"""
	# freight, CHA, transport and insurance on shipments, by the month the goods were invoiced
	charges_sql = """select year(si.posting_date), month(si.posting_date), sum(esc.amount)
		from `tabExport Shipment Charge` esc join `tabExport Shipment` es on es.name = esc.parent
		join `tabSales Invoice Item` sii on sii.sales_order = es.sales_order
		join `tabSales Invoice` si on si.name = sii.parent and si.docstatus = 1
		where si.company = %s and si.posting_date between %s and %s group by 1, 2"""
	end = add_days(add_months(fy, 12), -1)
	sales = month_sums(sales_sql, comp, fy, end)
	purchases = month_sums(purchase_sql, comp, fy, end)
	charges = month_sums(charges_sql, comp, fy, end)
	last_fy = add_months(fy, -12)
	last = month_sums(sales_sql, comp, last_fy, add_days(fy, -1))
	actual, expense, last_year = [], [], []
	for m in months:
		key, prev = (m.year, m.month), (m.year - 1, m.month)
		started = m <= t
		actual.append(lakh(sales.get(key, 0)) if started else None)
		expense.append(lakh(purchases.get(key, 0) + charges.get(key, 0)) if started else None)
		last_year.append(lakh(last.get(prev, 0)))
	year_sales = sum(sales.values())
	year_expense = sum(purchases.values()) + sum(charges.values())
	return {
		"labels": [m.strftime("%b") for m in months],
		"actual_l": actual, "expense_l": expense, "last_year_l": last_year,
		"has_last_year": any(last_year),
		"year_so_far": year_sales, "expenses_so_far": year_expense,
		"vs_last_year": pct_change(year_sales, sum(last.values())),
		"expense_note": "Expenses = supplier invoices + shipment charges (transport, CHA, freight, insurance)",
	}


def actions(orders, docs, gst, cfg, t):
	out = []
	for o in orders:
		if o.money == "Overdue":
			out.append({"tone": "red", "text": f"{o.next_action} from {o.customer_name}" if o.next_action.startswith("Collect") else o.next_action,
				"chip": f"due {formatdate(o.money_due_date, 'dd MMM')}", "route": ["Form", "Sales Order", o.sales_order]})
	for d in docs:
		if d.is_late:
			out.append({"tone": "red", "text": f"Get {d.document_type} for {d.export_shipment} ({d.responsible_party})",
				"chip": f"{d.days_late} days late", "route": ["Form", "Export Shipment", d.export_shipment]})
	for g in gst:
		if g.status == "Not Exported" and g.color != export_rules.GREEN:
			out.append({"tone": "red" if g.color == export_rules.RED else "amber", "text": f"Export goods of {g.purchase_invoice} (0.1% GST)",
				"chip": f"{g.days_left} days left", "route": ["query-report", "GST 90-Day Tracker", {}]})
	for d in docs:
		if not d.is_late and d.is_mandatory and d.due_date and getdate(d.due_date) <= add_days(t, 2):
			out.append({"tone": "amber", "text": f"{d.document_type} for {d.export_shipment} due soon ({d.responsible_party})",
				"chip": formatdate(d.due_date, "dd MMM"), "route": ["Form", "Export Shipment", d.export_shipment]})
	rodtep = sum(export_rules.unclaimed_rodtep(export_rules.invoices_for_order(o.sales_order)) for o in orders if o.sales_invoice)
	if rodtep and cfg.rodtep_valid_until:
		out.append({"tone": "amber", "text": f"Claim RoDTEP {inr(rodtep)}", "chip": f"by {formatdate(cfg.rodtep_valid_until, 'dd MMM')}",
			"route": ["List", "Rodtep Claim", {}]})
	for o in orders:
		if o.money == "Paid":
			out.append({"tone": "blue", "text": f"Close BRC for {o.sales_invoice} ({o.customer_name})", "chip": "paid",
				"route": ["List", "BRC Management", {"invoice_no": o.sales_invoice}]})
	return out[:8]


def customer_country(customer):
	address = frappe.db.get_value("Customer", customer, "customer_primary_address")
	return frappe.db.get_value("Address", address, "country") if address else ""


def receivables(invoices, t):
	buckets = ["Not due yet", "1-30 days late", "31-60 days late", "Over 60 days late"]
	per = {}
	for r in invoices:
		late = date_diff(t, r.due_date)
		i = 0 if late <= 0 else 1 if late <= 30 else 2 if late <= 60 else 3
		row = per.setdefault(r.customer, {"customer": r.customer_name, "country": customer_country(r.customer), "values": [0, 0, 0, 0]})
		row["values"][i] += r.base_outstanding
	rows = [{**r, "values_l": [lakh(v) for v in r.pop("values")]} for r in per.values()]
	return {"buckets": buckets, "rows": sorted(rows, key=lambda r: -sum(r["values_l"]))}


def cash_plan(comp, t, invoices, orders):
	start, _ = gl_balance(comp, {"account_type": ["in", ["Bank", "Cash"]]}, t)
	horizon = add_days(t, 30)
	from_invoices = sum(r.base_outstanding for r in invoices if getdate(r.due_date) <= horizon)
	rate =frappe.db.get_value("Currency Exchange", {"from_currency": "USD", "to_currency": "INR"}, "exchange_rate", order_by="date desc") or 90
	advances = sum(flt(o.money_due) * flt(rate) for o in orders if o.money in ("Advance Due", "Overdue") and not o.sales_invoice)
	suppliers = flt(
		frappe.db.sql(
			"""select sum(outstanding_amount) from `tabPurchase Invoice`
			where company = %s and docstatus = 1 and outstanding_amount > 0 and due_date <= %s""",
			(comp, horizon),
		)[0][0]
	)
	steps = [["Today", lakh(start), "start", "Bank and EEFC balances"]]
	if from_invoices:
		steps.append(["From customers", lakh(from_invoices), "in", "Export invoices due in the next 30 days, overdue included"])
	if advances:
		steps.append(["Advances", lakh(advances), "in", "Order advances due, overdue included"])
	if suppliers:
		steps.append(["Suppliers", -lakh(suppliers), "out", "Supplier invoices due in the next 30 days, overdue included"])
	end = start + from_invoices + advances - suppliers
	steps.append(["In 30 days", lakh(end), "end", "Expected balance if everyone pays on time"])
	return {"steps_l": steps}


def gst_card(comp, t):
	"""Exports go under LUT (no IGST charged); GST paid to suppliers builds up as input credit."""
	input_accounts = frappe.get_all("Account", filters={"company": comp, "is_group": 0, "account_name": ["like", "Input Tax %GST%"]}, pluck="name")
	input_accounts = [a for a in input_accounts if "RCM" not in a]
	credit = 0
	history = []
	if input_accounts:
		credit = flt(frappe.db.sql(
			"select sum(debit - credit) from `tabGL Entry` where is_cancelled = 0 and account in %s and posting_date <= %s", (input_accounts, t)
		)[0][0])
		for i in range(5, -1, -1):
			m = get_first_day(add_months(t, -i))
			v = flt(frappe.db.sql(
				"select sum(debit) from `tabGL Entry` where is_cancelled = 0 and account in %s and posting_date between %s and %s",
				(input_accounts, m, get_last_day(m)),
			)[0][0])
			history.append([m.strftime("%b"), round(v, 2)])
	next_month = get_first_day(add_months(t, 1))
	return {
		"month": t.strftime("%B"),
		"on_exports": 0,
		"paid_this_month": history[-1][1] if history else 0,
		"credit": credit,
		"history": history,
		"filings": [["GSTR-1", str(add_days(next_month, 10))], ["GSTR-3B", str(add_days(next_month, 19))]],
		"route": ["query-report", "General Ledger", {"company": comp, "account": input_accounts}],
	}


def realisation(invoices, cfg, t):
	limit = cfg.export_payment_months or 9
	buckets = ["Under 3 months", "3 to 6 months", f"6 to {limit} months", f"Over {limit} months (RBI limit)"]
	values = [0, 0, 0, 0]
	lists = [[], [], [], []]
	for r in invoices:
		since = getdate(r.shipped_on or r.shipping_bill_date or r.posting_date)
		months = date_diff(t, since) / 30.4
		i = 0 if months < 3 else 1 if months < 6 else 2 if months < limit else 3
		values[i] += r.base_outstanding
		lists[i].append([r.name, r.customer_name, formatdate(since, "dd MMM"), lakh(r.base_outstanding)])
	return {"buckets": buckets, "values_l": [lakh(v) for v in values], "invoices": lists}


def govt_money(comp, cfg, t):
	receivable = frappe.db.get_value("Company", comp, "meis_receivable_account")
	due = flt(frappe.db.sql("select sum(debit - credit) from `tabGL Entry` where account = %s and is_cancelled = 0", receivable)[0][0]) if receivable else 0
	claimed = flt(frappe.db.sql(
		"select sum(total_debit_amount) from `tabRodtep Claim` where company = %s and docstatus = 1 and posting_date >= %s", (comp, fiscal_year_start(t))
	)[0][0])
	days = date_diff(cfg.rodtep_valid_until, t) if cfg.rodtep_valid_until else None
	rows = [{
		"name": "RoDTEP", "due_l": lakh(due), "received_l": lakh(claimed),
		"note": f"Scheme valid until {formatdate(cfg.rodtep_valid_until, 'dd MMM yyyy')}" + (f" ({days} days)" if days is not None else ""),
		"tone": "amber" if due and days is not None and days <= 30 else "green", "route": ["List", "Rodtep Claim", {}],
	}]
	drawback_account = frappe.db.get_value("Company", comp, "duty_drawback_receivable_account")
	drawback = flt(frappe.db.sql("select sum(debit - credit) from `tabGL Entry` where account = %s and is_cancelled = 0", drawback_account)[0][0]) if drawback_account else 0
	drawback_claimed = flt(frappe.db.sql("select sum(total_amount) from `tabDuty DrawBack Claim` where docstatus = 1")[0][0]) if frappe.get_meta("Duty DrawBack Claim").has_field("total_amount") else 0
	rows.append({
		"name": "Duty drawback", "due_l": lakh(drawback), "received_l": lakh(drawback_claimed),
		"note": "No drawback rate on these items" if not drawback and not drawback_claimed else "Credited after the claim",
		"tone": "green", "route": ["List", "Duty DrawBack Claim", {}],
	})
	return rows


STATUS_LABEL = {"Planning": "Booked", "Loading": "Loading", "Shipped": "At sea", "Arrived": "Arrived"}


def shipments(t):
	rows = []
	for es in frappe.get_all(
		"Export Shipment",
		filters={"status": ["in", list(STATUS_LABEL)]},
		fields=["name", "customer_name", "port_of_discharge", "etd", "eta", "loading_date", "shipped_on", "status", "no_of_containers", "sales_order", "base_total_amount"],
		order_by="etd",
	):
		status = STATUS_LABEL[es.status]
		if es.status == "Shipped" and es.eta and getdate(es.eta) < t:
			status = "Late"
		if es.status in ("Planning", "Loading") and es.etd and getdate(es.etd) < t:
			status = "Late"
		value = flt(es.base_total_amount) or flt(frappe.db.get_value("Sales Order", es.sales_order, "base_grand_total"))
		rows.append({
			"name": es.name, "buyer": es.customer_name, "to": es.port_of_discharge,
			"start": str(es.shipped_on or es.etd or es.loading_date or t), "end": str(es.eta or add_days(es.etd or t, 20)),
			"status": status, "containers": cint(es.no_of_containers) or 1, "value_l": lakh(value),
		})
	arrived = frappe.get_all("Export Shipment", filters={"arrived_on": [">=", str(add_days(t, -90))]}, fields=["arrived_on", "eta"])
	on_time = round(sum(1 for a in arrived if a.eta and getdate(a.arrived_on) <= getdate(a.eta)) / len(arrived) * 100) if arrived else None
	return {"on_time": on_time, "rows": rows, "route": ["List", "Export Shipment", {}]}


def funnel(t):
	start = str(add_days(t, -90))
	q = frappe.db.sql("select count(*), sum(base_grand_total) from `tabQuotation` where docstatus = 1 and transaction_date >= %s", start)[0]
	so = frappe.db.sql("select count(*), sum(base_grand_total) from `tabSales Order` where docstatus = 1 and transaction_date >= %s", start)[0]
	shipped = frappe.db.sql(
		"""select count(*), sum(so.base_grand_total) from `tabExport Shipment` es join `tabSales Order` so on so.name = es.sales_order
		where es.shipped_on >= %s""",
		start,
	)[0]
	return [
		{"stage": "Enquiries", "count": frappe.db.count("Lead") + frappe.db.count("Opportunity", {"opportunity_from": "Customer", "transaction_date": [">=", start]}), "value_l": None, "route": ["List", "Lead", {}]},
		{"stage": "Quotes sent", "count": cint(q[0]), "value_l": lakh(q[1]), "route": ["List", "Quotation", {"docstatus": 1}]},
		{"stage": "Orders won", "count": cint(so[0]), "value_l": lakh(so[1]), "route": ["List", "Sales Order", {"docstatus": 1}]},
		{"stage": "Shipped", "count": cint(shipped[0]), "value_l": lakh(shipped[1]), "route": ["List", "Export Shipment", {"shipped_on": ["is", "set"]}]},
	]


def stock(comp):
	rows = frappe.db.sql(
		"""select b.item_code, i.item_name, sum(b.actual_qty) as qty, max(ifnull(r.warehouse_reorder_level, 0)) as min_qty
		from `tabBin` b join `tabItem` i on i.name = b.item_code
		join `tabWarehouse` w on w.name = b.warehouse and w.company = %s
		left join `tabItem Reorder` r on r.parent = i.name
		where b.actual_qty > 0 group by b.item_code order by qty desc""",
		comp,
		as_dict=True,
	)
	out = []
	for r in rows:
		qty, low = round(flt(r.qty), 2), flt(r.min_qty)
		out.append({"item": r.item_name, "qty": qty, "min": low, "max": max(qty * 1.5, low * 2, 1), "item_code": r.item_code})
	return out


def stock_value(comp):
	return flt(frappe.db.sql(
		"select sum(b.stock_value) from `tabBin` b join `tabWarehouse` w on w.name = b.warehouse where w.company = %s", comp
	)[0][0])


def markets(comp, t):
	fy = fiscal_year_start(t)

	def by_country(start, end):
		out = {}
		for customer, value in frappe.db.sql(
			"""select customer, sum(base_grand_total) from `tabSales Invoice`
			where company = %s and docstatus = 1 and posting_date between %s and %s group by customer""",
			(comp, start, end),
		):
			country = customer_country(customer) or "Other"
			row = out.setdefault(country, {"value": 0, "buyers": set()})
			row["value"] += flt(value)
			row["buyers"].add(customer)
		return out

	now = by_country(fy, t)
	before = by_country(add_months(fy, -12), add_days(add_months(t, -12), 0))
	return [
		{"name": c, "value_l": lakh(r["value"]), "buyers": len(r["buyers"]), "change": pct_change(r["value"], before.get(c, {}).get("value"))}
		for c, r in now.items()
	]


def health(data, orders, docs, gst):
	"""0-100: starts at 100 and loses points for money overdue, late documents, GST deadlines and
	shipments late. A simple, explainable score for the header, not an accounting measure."""
	score = 100
	reasons = []
	overdue = [o for o in orders if o.money == "Overdue"]
	if overdue:
		score -= min(10 * len(overdue), 30)
		reasons.append(f"{len(overdue)} order(s) with money overdue")
	late_docs = [d for d in docs if d.is_late]
	if late_docs:
		score -= min(5 * len(late_docs), 20)
		reasons.append(f"{len(late_docs)} late document(s)")
	red_gst = [g for g in gst if g.color == export_rules.RED]
	amber_gst = [g for g in gst if g.color == export_rules.AMBER]
	if red_gst or amber_gst:
		score -= 10 * len(red_gst) + 3 * len(amber_gst)
		reasons.append(f"{len(red_gst) + len(amber_gst)} GST export deadline(s) close")
	late_ships = [s for s in data["shipments"]["rows"] if s["status"] == "Late"]
	if late_ships:
		score -= 5 * len(late_ships)
		reasons.append(f"{len(late_ships)} shipment(s) late")
	score = max(score, 0)
	label = "Good" if score >= 80 else "Watch" if score >= 60 else "Needs attention"
	return {"score": score, "label": label, "reasons": reasons}


def inr(value):
	v = flt(value)
	if abs(v) >= 1e7:
		return f"₹{v / 1e7:.2f} Cr"
	if abs(v) >= 1e5:
		return f"₹{v / 1e5:.1f} L"
	return f"₹{v:,.0f}"

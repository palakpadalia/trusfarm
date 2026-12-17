"""Business rules for TrusFarm's export orders, shared by the reports, the dashboards and the alerts.

One place decides what "overdue", "late" and "GST warning" mean. Reports and dashboards call
order_rows(), gst_rows() and document_rows() and only format the result. Limits come from
TrusFarm Export Settings, never from this code.

Colours: green = done, amber = waiting, red = late or overdue.
"""

import frappe
from frappe.utils import add_days, add_months, cint, date_diff, flt, fmt_money, formatdate, getdate, today

from trusfarm_demo.document_tracker import is_late, is_received

GREEN, AMBER, RED = "green", "orange", "red"

DOCUMENT_STATES = ("Not Started", "Pending", "Partly Received", "Complete", "Sent to Buyer")
GOODS_STATES = ("Awaiting Goods", "Received", "Planning", "Loading", "Shipped", "Arrived", "Delivered")
MONEY_STATES = ("Advance Due", "Advance Received", "Balance Due", "Overdue", "Paid", "BRC Closed")
GST_STATES = ("Exported", "Exported Late", "Not Exported")


def settings():
	s = frappe.get_cached_doc("TrusFarm Export Settings")
	return frappe._dict(
		gst_export_days=cint(s.gst_export_days),
		gst_warning_days=cint(s.gst_warning_days),
		gst_tax_template=s.gst_tax_template,
		export_payment_months=cint(s.export_payment_months),
		rodtep_valid_until=getdate(s.rodtep_valid_until) if s.rodtep_valid_until else None,
		low_margin_percent=flt(s.get("low_margin_percent") or 8),
		alert_role=s.alert_role,
	)


def usd(amount, currency="USD"):
	return f"{currency} {fmt_money(flt(amount), precision=0)}"


# --- order status -----------------------------------------------------------------------------------


def order_rows(on_date=None, sales_orders=None):
	"""One dict per submitted Sales Order with its documents, goods and money state and next action."""
	on_date = getdate(on_date or today())
	cfg = settings()
	filters = {"docstatus": 1}
	if sales_orders:
		filters["name"] = ["in", sales_orders]
	orders = frappe.get_all(
		"Sales Order",
		filters=filters,
		fields=["name", "customer", "customer_name", "grand_total", "currency", "transaction_date", "advance_paid", "demo_ref"],
		order_by="transaction_date desc, name desc",
	)
	return [order_row(o, cfg, on_date) for o in orders]


def order_row(order, cfg, on_date):
	items = frappe.get_all("Sales Order Item", filters={"parent": order.name}, fields=["item_code", "item_name"], order_by="idx")
	purchase = purchase_for_order(order.name)
	shipment = shipment_for_order(order.name)
	invoices = invoices_for_order(order.name)
	docs = documents_state(shipment, on_date)
	goods = goods_state(purchase, shipment, on_date)
	money = money_state(order, invoices, shipment, cfg, on_date)
	row = frappe._dict(
		sales_order=order.name,
		demo_ref=order.demo_ref,
		customer=order.customer,
		customer_name=order.customer_name,
		item_code=items[0].item_code if items else None,
		item_name=", ".join(i.item_name for i in items),
		value=flt(order.grand_total),
		currency=order.currency,
		supplier=purchase.supplier,
		purchase_order=purchase.purchase_order,
		export_shipment=shipment.name if shipment else None,
		etd=shipment.etd if shipment else None,
		eta=shipment.eta if shipment else None,
		documents=docs.label,
		documents_color=docs.color,
		documents_late=docs.late,
		goods=goods.label,
		goods_color=goods.color,
		money=money.label,
		money_color=money.color,
		money_due=money.amount,
		money_due_date=money.due_date,
		sales_invoice=invoices[0].name if invoices else None,
	)
	row.next_action = next_action(row, docs, goods, money, shipment, invoices, purchase, cfg)
	row.is_late = RED in (docs.color, goods.color, money.color)
	return row


def purchase_for_order(sales_order):
	"""Purchase Orders bought for this order (Purchase Order Item.sales_order) and whether they arrived."""
	lines = frappe.db.sql(
		"""select po.name, po.supplier, po.schedule_date, poi.name as po_item
		from `tabPurchase Order Item` poi join `tabPurchase Order` po on po.name = poi.parent
		where poi.sales_order = %s and po.docstatus = 1 order by po.transaction_date""",
		sales_order,
		as_dict=True,
	)
	received = bool(lines) and bool(
		frappe.db.sql(
			"""select 1 from `tabPurchase Receipt Item` pri join `tabPurchase Receipt` pr on pr.name = pri.parent
			where pr.docstatus = 1 and pri.purchase_order_item in %s limit 1""",
			([l.po_item for l in lines],),
		)
	)
	return frappe._dict(
		purchase_order=lines[0].name if lines else None,
		supplier=lines[0].supplier if lines else None,
		expected=lines[0].schedule_date if lines else None,
		received=received,
	)


def shipment_for_order(sales_order):
	name = frappe.db.get_value("Export Shipment", {"sales_order": sales_order}, "name", order_by="creation desc")
	return frappe.get_doc("Export Shipment", name) if name else None


def invoices_for_order(sales_order):
	names = frappe.get_all("Sales Invoice Item", filters={"sales_order": sales_order, "docstatus": 1}, pluck="parent", distinct=True)
	if not names:
		return []
	return frappe.get_all(
		"Sales Invoice",
		filters={"name": ["in", names], "docstatus": 1},
		fields=["name", "grand_total", "outstanding_amount", "due_date", "currency", "posting_date"],
		order_by="posting_date",
	)


def documents_state(shipment, on_date):
	if not shipment:
		return frappe._dict(label="Not Started", color=AMBER, late=0, late_rows=[], pending_rows=[])
	rows = shipment.required_documents or []
	late_rows = sorted([r for r in rows if is_late(r, on_date)], key=lambda r: getdate(r.due_date))
	pending = sorted(
		[r for r in rows if r.is_mandatory and not is_received(r)],
		key=lambda r: (getdate(r.due_date) if r.due_date else getdate("2999-12-31"), r.idx),
	)
	status = shipment.document_status or "Pending"
	label = status + (f" ({len(late_rows)} late)" if late_rows else "")
	color = RED if late_rows else GREEN if status in ("Complete", "Sent to Buyer") else AMBER
	return frappe._dict(label=label, status=status, color=color, late=len(late_rows), late_rows=late_rows, pending_rows=pending)


def goods_state(purchase, shipment, on_date):
	if shipment:
		label = "Delivered" if shipment.status in ("Delivered", "Final Costing") else shipment.status
		late = (label in ("Planning", "Loading") and shipment.etd and getdate(shipment.etd) < on_date) or (
			label == "Shipped" and shipment.eta and getdate(shipment.eta) < on_date
		)
	elif purchase.received:
		label, late = "Received", False
	else:
		label = "Awaiting Goods"
		late = bool(purchase.expected and getdate(purchase.expected) < on_date)
	color = GREEN if label == "Delivered" else RED if late else AMBER
	return frappe._dict(label=label, color=color)


def money_state(order, invoices, shipment, cfg, on_date):
	if invoices:
		brcs = [frappe.db.get_value("BRC Management", {"invoice_no": i.name, "docstatus": ["<", 2]}, "status") for i in invoices]
		if all(b == "Completed" for b in brcs):
			return frappe._dict(label="BRC Closed", color=GREEN, amount=0, due_date=None)
		outstanding = sum(flt(i.outstanding_amount) for i in invoices)
		if outstanding <= 0:
			return frappe._dict(label="Paid", color=GREEN, amount=0, due_date=None)
		due = min(getdate(i.due_date) for i in invoices if flt(i.outstanding_amount) > 0)
		# export proceeds must arrive within the set months of shipment
		deadline = add_months(getdate(shipment.shipped_on), cfg.export_payment_months) if shipment and shipment.shipped_on else None
		overdue = due < on_date or (deadline and deadline < on_date)
		return frappe._dict(label="Overdue" if overdue else "Balance Due", color=RED if overdue else AMBER, amount=outstanding, due_date=due, deadline=deadline)
	if flt(order.advance_paid) > 0:
		return frappe._dict(label="Advance Received", color=GREEN, amount=0, due_date=None)
	schedule = frappe.get_all("Payment Schedule", filters={"parent": order.name, "parenttype": "Sales Order"}, fields=["due_date", "payment_amount"], order_by="idx", limit=1)
	amount = flt(schedule[0].payment_amount) if schedule else flt(order.grand_total)
	due = getdate(schedule[0].due_date) if schedule else None
	overdue = bool(due and due < on_date)
	return frappe._dict(label="Overdue" if overdue else "Advance Due", color=RED if overdue else AMBER, amount=amount, due_date=due, advance=True)


def unclaimed_rodtep(invoices):
	"""RoDTEP booked on these invoices (exim's "RODTEP Entry" Journal Entries) not yet in a submitted claim."""
	if not invoices:
		return 0
	child = frappe.get_meta("Rodtep Claim").get_field("rodtep_details").options
	claimed = set(frappe.get_all(child, filters={"docstatus": 1}, pluck="je_no"))
	total = 0
	for je in frappe.get_all(
		"Journal Entry", filters={"voucher_type": "RODTEP Entry", "cheque_no": ["in", [i.name for i in invoices]], "docstatus": 1}, fields=["name", "total_debit"]
	):
		if je.name not in claimed:
			total += flt(je.total_debit)
	return total


def next_action(row, docs, goods, money, shipment, invoices, purchase, cfg):
	"""One short sentence: the most urgent thing to do on this order."""

	def get_doc(r):
		party = r.responsible_party or "the responsible party"
		if r.tracker_status == "Draft Received":
			return f"Check {r.document_type} from {party}"
		return f"Get {r.document_type} from {party}"

	# 1. late documents, oldest first
	if docs.late_rows:
		return get_doc(docs.late_rows[0])
	# 2. overdue money
	if money.label == "Overdue":
		if money.get("advance"):
			return f"Collect advance of {usd(money.amount, row.currency)}"
		return f"Collect {usd(money.amount, row.currency)}"
	# 3. goods not moving yet
	if goods.label == "Awaiting Goods":
		return f"Receive goods from {purchase.supplier}" if purchase.purchase_order else "Place purchase order"
	if goods.label == "Received":
		return "Create export shipment"
	if goods.label == "Planning":
		return "Book container and loading date"
	# 4. next document still to come
	if docs.pending_rows:
		return get_doc(docs.pending_rows[0])
	# 5. money still to come
	if money.label == "Balance Due":
		return f"Collect {usd(money.amount, row.currency)} by {formatdate(money.due_date)}"
	if money.label == "Advance Due":
		return f"Collect advance of {usd(money.amount, row.currency)} by {formatdate(money.due_date)}"
	if goods.label == "Shipped":
		return f"Track vessel, ETA {formatdate(shipment.eta)}"
	if goods.label == "Arrived":
		return "Confirm delivery with buyer"
	# 6. close the paperwork
	if money.label == "Paid":
		return "Close BRC with bank realisation"
	rodtep = unclaimed_rodtep(invoices)
	if rodtep:
		until = f" by {formatdate(cfg.rodtep_valid_until)}" if cfg.rodtep_valid_until else ""
		return f"Claim RoDTEP INR {fmt_money(rodtep, precision=0)}{until}"
	return "Nothing to do"


# --- GST 0.1% 90-day tracker ---------------------------------------------------------------------------


def gst_rows(on_date=None):
	"""One dict per submitted Purchase Invoice bought at the 0.1% merchant-export rate."""
	on_date = getdate(on_date or today())
	cfg = settings()
	lines = frappe.db.sql(
		"""select pi.name, pi.supplier, pi.supplier_name, pi.bill_no, pi.bill_date, pi.posting_date,
			pii.base_net_amount, pii.po_detail, pii.pr_detail
		from `tabPurchase Invoice Item` pii join `tabPurchase Invoice` pi on pi.name = pii.parent
		where pi.docstatus = 1 and pii.item_tax_template = %s
		order by pi.posting_date, pi.name, pii.idx""",
		cfg.gst_tax_template,
		as_dict=True,
	)
	rows = {}
	for line in lines:
		row = rows.get(line.name)
		if not row:
			invoice_date = getdate(line.bill_date or line.posting_date)
			row = rows[line.name] = frappe._dict(
				purchase_invoice=line.name,
				supplier=line.supplier,
				supplier_name=line.supplier_name,
				bill_no=line.bill_no,
				invoice_date=invoice_date,
				goods_value=0,
				sales_order=None,
				last_export_date=add_days(invoice_date, cfg.gst_export_days),
			)
		row.goods_value += flt(line.base_net_amount)
		row.sales_order = row.sales_order or order_for_purchase_line(line)
	for row in rows.values():
		set_gst_status(row, cfg, on_date)
	return sorted(rows.values(), key=lambda r: ({RED: 0, AMBER: 1, GREEN: 2}[r.color], getdate(r.last_export_date)))


def order_for_purchase_line(line):
	"""The Sales Order a purchase line was bought for: Purchase Order Item.sales_order, else the receipt line's."""
	if line.po_detail:
		so = frappe.db.get_value("Purchase Order Item", line.po_detail, "sales_order")
		if so:
			return so
	if line.pr_detail:
		return frappe.db.get_value("Purchase Receipt Item", line.pr_detail, "sales_order")
	return None


def shipping_bill_date(sales_order):
	if not sales_order:
		return None
	date = frappe.db.get_value("Export Shipment", {"sales_order": sales_order, "shipping_bill_date": ["is", "set"]}, "shipping_bill_date")
	if not date:
		invoices = frappe.get_all("Sales Invoice Item", filters={"sales_order": sales_order, "docstatus": 1}, pluck="parent", distinct=True)
		if invoices:
			date = frappe.db.get_value("Sales Invoice", {"name": ["in", invoices], "shipping_bill_date": ["is", "set"]}, "shipping_bill_date")
	return getdate(date) if date else None


def set_gst_status(row, cfg, on_date):
	row.demo_ref = frappe.db.get_value("Sales Order", row.sales_order, "demo_ref") if row.sales_order else None
	row.shipping_bill_date = shipping_bill_date(row.sales_order)
	row.status, row.color, row.days_left = gst_status(row.shipping_bill_date, row.last_export_date, cfg.gst_warning_days, on_date)


def gst_status(shipping_bill, last_export_date, warning_days, on_date):
	"""(status, colour, days left). Exported: shipping bill on or before the last date; Exported Late:
	after it; Not Exported: red past the last date, amber at warning_days or fewer, else green."""
	last = getdate(last_export_date)
	if shipping_bill:
		return ("Exported", GREEN, None) if getdate(shipping_bill) <= last else ("Exported Late", RED, None)
	days_left = date_diff(last, on_date)
	return "Not Exported", RED if days_left < 0 else AMBER if days_left <= warning_days else GREEN, days_left


# --- documents due --------------------------------------------------------------------------------------


def document_rows(on_date=None):
	"""One dict per required document not yet received, late ones first."""
	on_date = getdate(on_date or today())
	rows = []
	for es in frappe.get_all("Export Shipment", fields=["name", "customer", "customer_name", "sales_order", "status"]):
		for r in frappe.get_all(
			"Required Document",
			filters={"parent": es.name, "parenttype": "Export Shipment"},
			fields=["document_type", "tracker_status", "is_mandatory", "responsible_party", "responsible_person", "due_date", "idx"],
			order_by="idx",
		):
			if is_received(r):
				continue
			late = is_late(r, on_date)
			rows.append(
				frappe._dict(
					export_shipment=es.name,
					sales_order=es.sales_order,
					demo_ref=frappe.db.get_value("Export Shipment", es.name, "demo_ref"),
					customer=es.customer,
					customer_name=es.customer_name,
					document_type=r.document_type,
					tracker_status=r.tracker_status or "Pending",
					is_mandatory=r.is_mandatory,
					responsible_party=r.responsible_party,
					responsible_person=r.responsible_person,
					due_date=r.due_date,
					days_late=date_diff(on_date, r.due_date) if late else 0,
					is_late=late,
					color=RED if late else AMBER,
				)
			)
	return sorted(rows, key=lambda r: (not r.is_late, -r.days_late, getdate(r.due_date) if r.due_date else getdate("2999-12-31"), r.export_shipment))


# --- alerts (in-app only) -------------------------------------------------------------------------------


def alert_users(cfg):
	users = frappe.get_all("Has Role", filters={"role": cfg.alert_role, "parenttype": "User"}, pluck="parent", distinct=True)
	return [u for u in users if frappe.db.get_value("User", u, "enabled") and u != "Guest"]


def notify(users, subject, doctype, name, on_date):
	"""One in-app Notification Log per user, once a day per document and subject. Type "Alert" never
	sends an email (frappe hooks: notification_skip_email_types)."""
	made = 0
	for user in users:
		if frappe.db.exists(
			"Notification Log",
			{"for_user": user, "document_type": doctype, "document_name": name, "subject": subject, "creation": [">=", str(on_date)]},
		):
			continue
		frappe.get_doc(
			{"doctype": "Notification Log", "type": "Alert", "for_user": user, "subject": subject, "document_type": doctype, "document_name": name}
		).insert(ignore_permissions=True)
		made += 1
	return made


def alerts(on_date=None):
	"""Daily: late documents, overdue payments and the GST warning, as in-app notifications."""
	on_date = getdate(on_date or today())
	cfg = settings()
	users = alert_users(cfg)
	out = []
	for d in document_rows(on_date):
		if d.is_late:
			out.append((f"Late document: {d.document_type} for {d.export_shipment} ({d.customer_name}), {d.days_late} days late", "Export Shipment", d.export_shipment))
	for o in order_rows(on_date):
		if o.money == "Overdue":
			doctype, name = ("Sales Invoice", o.sales_invoice) if o.sales_invoice else ("Sales Order", o.sales_order)
			out.append((f"Overdue payment: {usd(o.money_due, o.currency)} from {o.customer_name} ({o.sales_order}), due {formatdate(o.money_due_date)}", doctype, name))
	for g in gst_rows(on_date):
		if g.status == "Not Exported" and g.color in (AMBER, RED):
			when = f"{g.days_left} days left" if g.days_left >= 0 else f"{-g.days_left} days past"
			out.append((f"GST 0.1%: export goods of {g.purchase_invoice} ({g.supplier_name}) by {formatdate(g.last_export_date)}, {when}", "Purchase Invoice", g.purchase_invoice))
	made = sum(notify(users, subject, doctype, name, on_date) for subject, doctype, name in out)
	frappe.db.commit()
	return {"alerts": len(out), "notifications_created": made, "users": users, "subjects": [s for s, *_ in out]}

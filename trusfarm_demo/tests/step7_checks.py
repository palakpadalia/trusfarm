"""Step 7 checks: the three reports, the settings and the alerts, compared with the step 6 mock data.

Run: bench --site trusfarm.local execute trusfarm_demo.tests.step7_checks.run

Reads the reports through their execute() functions (what the browser calls). Settings changes
are rolled back. The alert check runs the real daily alert job, so today's in-app notifications stay
(a second run the same day adds none).
"""

import frappe
from frappe.utils import add_days, flt, getdate, today

from trusfarm_demo import export_rules
from trusfarm_demo.tests.step4_checks import Checks
from trusfarm_demo.trusfarm_export.report.documents_due.documents_due import execute as documents_due
from trusfarm_demo.trusfarm_export.report.gst_90_day_tracker.gst_90_day_tracker import execute as gst_tracker
from trusfarm_demo.trusfarm_export.report.order_status.order_status import execute as order_status

EXPECTED_MONEY = {
	"TF-01": "BRC Closed", "TF-02": "Paid", "TF-03": "Overdue", "TF-04": "Balance Due", "TF-05": "Balance Due",
	"TF-06": "Balance Due", "TF-07": "Advance Received", "TF-08": "Balance Due", "TF-09": "Advance Received", "TF-10": "Overdue",
}
EXPECTED_GOODS = {
	"TF-01": "Delivered", "TF-02": "Delivered", "TF-03": "Arrived", "TF-04": "Shipped", "TF-05": "Shipped",
	"TF-06": "Loading", "TF-07": "Planning", "TF-08": "Loading", "TF-09": "Awaiting Goods", "TF-10": "Awaiting Goods",
}
COLOURS = {"green", "orange", "red"}


def by_ref(rows):
	return {r.demo_ref: r for r in rows}


def run():
	c = Checks()
	t = getdate(today())
	try:
		order_checks(c)
		gst_checks(c, t)
		document_checks(c, t)
		settings_checks(c, t)
		alert_checks(c)
	finally:
		frappe.db.rollback()
		frappe.clear_cache(doctype="TrusFarm Export Settings")
	return c.report()


def order_checks(c):
	cols, rows = order_status({})
	refs = by_ref(rows)
	submitted = frappe.db.count("Sales Order", {"docstatus": 1})
	c.eq("Order Status: one row per submitted Sales Order", len(rows), submitted)
	c.eq("Order Status: rows are TF-01 to TF-10", sorted(refs), sorted(EXPECTED_MONEY))
	for ref, money in EXPECTED_MONEY.items():
		c.eq(f"Money {ref}", refs[ref].money if ref in refs else None, money)
	for ref, goods in EXPECTED_GOODS.items():
		c.eq(f"Goods {ref}", refs[ref].goods if ref in refs else None, goods)
	c.eq("Documents TF-04 shows the late count", refs["TF-04"].documents, "Partly Received (2 late)")
	c.eq("Documents TF-09 / TF-10 Not Started", (refs["TF-09"].documents, refs["TF-10"].documents), ("Not Started", "Not Started"))
	c.eq("Documents TF-01/02/03/05 Sent to Buyer", {refs[r].documents for r in ("TF-01", "TF-02", "TF-03", "TF-05")}, {"Sent to Buyer"})
	c.true(
		"Every coloured column has words and a colour",
		all(r[f] and r[f + "_color"] in COLOURS for r in rows for f in ("documents", "goods", "money")),
	)
	c.eq("Red only where late or overdue", sorted(r.demo_ref for r in rows if r.is_late), ["TF-03", "TF-04", "TF-10"])
	c.eq("Next action TF-04", refs["TF-04"].next_action, "Get Final BL from Forwarder")
	c.eq("Next action TF-03", refs["TF-03"].next_action, "Collect USD 16,492")
	c.eq("Next action TF-10", refs["TF-10"].next_action, "Collect advance of USD 7,410")
	c.eq("Next action TF-01", refs["TF-01"].next_action, "Nothing to do")
	c.true("Every next action is one short sentence", all(r.next_action and len(r.next_action) <= 60 and "\n" not in r.next_action for r in rows))
	c.eq("Supplier comes from the Purchase Order linked to the order", refs["TF-09"].supplier, "Tilvara Oilseeds")
	c.eq("TF-09 has a supplier but no shipment yet", (refs["TF-09"].export_shipment, refs["TF-10"].supplier), (None, None))
	link_cols = {col["fieldname"]: col.get("options") for col in cols if col["fieldtype"] == "Link"}
	c.eq("Rows open their records (link columns)", (link_cols.get("sales_order"), link_cols.get("export_shipment"), link_cols.get("supplier")), ("Sales Order", "Export Shipment", "Supplier"))
	c.eq("Value TF-01 (USD)", flt(refs["TF-01"].value), 37100.0)

	# filters
	c.eq("Filter buyer (Lionbay)", sorted(r.demo_ref for r in order_status({"customer": "Lionbay Spice Trading Pte Ltd"})[1]), ["TF-01", "TF-08"])
	c.eq("Filter documents (Partly Received)", sorted(r.demo_ref for r in order_status({"documents": "Partly Received"})[1]), ["TF-04", "TF-06", "TF-07", "TF-08"])
	c.eq("Filter goods (Shipped)", sorted(r.demo_ref for r in order_status({"goods": "Shipped"})[1]), ["TF-04", "TF-05"])
	c.eq("Filter money (Balance Due)", sorted(r.demo_ref for r in order_status({"money": "Balance Due"})[1]), ["TF-04", "TF-05", "TF-06", "TF-08"])
	c.eq("Filter only late", sorted(r.demo_ref for r in order_status({"only_late": 1})[1]), ["TF-03", "TF-04", "TF-10"])


def gst_checks(c, t):
	_, rows = gst_tracker({})
	refs = by_ref(rows)
	pis = frappe.db.sql(
		"""select count(distinct pi.name) from `tabPurchase Invoice` pi join `tabPurchase Invoice Item` pii on pii.parent = pi.name
		where pi.docstatus = 1 and pii.item_tax_template = 'GST 0.1% Merchant Export - TF'"""
	)[0][0]
	c.eq("GST: one row per 0.1% Purchase Invoice", len(rows), pis)
	c.eq("GST: rows are TF-01 to TF-08 (TF-09/10 not received)", sorted(refs), [f"TF-0{i}" for i in range(1, 9)])
	linked = all(
		r.sales_order == frappe.db.get_value("Purchase Order Item", frappe.db.get_value("Purchase Invoice Item", {"parent": r.purchase_invoice}, "po_detail"), "sales_order")
		for r in rows
	)
	c.true("GST: order comes from Purchase Order Item.sales_order (not the item name)", linked and all(r.sales_order for r in rows))
	c.eq("GST: TF-01 and TF-08 (same item, Cumin SQ) link to different orders", refs["TF-01"].sales_order != refs["TF-08"].sales_order, True)
	c.eq("GST: TF-07 days left", refs["TF-07"].days_left, 10)
	c.eq("GST: TF-07 is the only amber row", [r.demo_ref for r in rows if r.color == "orange"], ["TF-07"])
	c.eq("GST: no red row", [r.demo_ref for r in rows if r.color == "red"], [])
	c.eq("GST: exported within 90 days", sorted(r.demo_ref for r in rows if r.status == "Exported"), ["TF-01", "TF-02", "TF-03", "TF-04", "TF-05"])
	c.eq("GST: not exported", sorted(r.demo_ref for r in rows if r.status == "Not Exported"), ["TF-06", "TF-07", "TF-08"])
	c.eq("GST: last export date = invoice date + 90", all(getdate(r.last_export_date) == getdate(add_days(r.invoice_date, 90)) for r in rows), True)
	c.eq("GST: TF-07 goods value", flt(refs["TF-07"].goods_value), 13 * 115000.0)

	# rules at other dates
	later = {r.demo_ref: r for r in export_rules.gst_rows(add_days(t, 11))}
	c.eq("GST rule: TF-07 red once past 90 days", (later["TF-07"].days_left, later["TF-07"].color), (-1, "red"))
	earlier = {r.demo_ref: r for r in export_rules.gst_rows(add_days(t, -5))}
	c.eq("GST rule: TF-07 amber with exactly 15 days left", (earlier["TF-07"].days_left, earlier["TF-07"].color), (15, "orange"))
	earlier = {r.demo_ref: r for r in export_rules.gst_rows(add_days(t, -6))}
	c.eq("GST rule: TF-07 green with 16 days left", (earlier["TF-07"].days_left, earlier["TF-07"].color), (16, "green"))
	last = add_days(t, -10)
	c.eq("GST rule: shipping bill on the last day is Exported", export_rules.gst_status(last, last, 15, t), ("Exported", "green", None))
	c.eq("GST rule: shipping bill a day after is Exported Late", export_rules.gst_status(add_days(last, 1), last, 15, t), ("Exported Late", "red", None))
	c.eq("GST rule: not exported, last day today is amber, 0 days", export_rules.gst_status(None, t, 15, t), ("Not Exported", "orange", 0))


def document_checks(c, t):
	_, rows = documents_due({})
	c.eq("Documents Due: 2 late rows", sum(1 for r in rows if r.is_late), 2)
	c.eq("Documents Due: late ones first, both TF-04", [(r.demo_ref, r.document_type) for r in rows[:2]], [("TF-04", "Final BL"), ("TF-04", "Certificate of Origin")])
	c.eq("Documents Due: days late", [r.days_late for r in rows[:2]], [5, 3])
	c.true("Documents Due: no received document listed", all(r.tracker_status not in ("Final Received", "Sent to Buyer") for r in rows))
	c.eq("Filter only late", [r.document_type for r in documents_due({"only_late": 1})[1]], ["Final BL", "Certificate of Origin"])
	fw = documents_due({"responsible_party": "Forwarder"})[1]
	c.true("Filter responsible party (Forwarder)", fw and all(r.responsible_party == "Forwarder" for r in fw))
	es = frappe.db.get_value("Export Shipment", {"demo_ref": "TF-08"})
	tf08 = documents_due({"export_shipment": es})[1]
	c.eq("Filter shipment (TF-08)", {r.demo_ref for r in tf08}, {"TF-08"})
	c.eq(
		"TF-08 pending: Phyto, Fumigation, SB, Final BL, CoO, Insurance, Draft BL (Draft Received)",
		sorted(r.document_type for r in tf08 if r.is_mandatory),
		sorted(["Phytosanitary Certificate", "Fumigation Certificate", "Shipping Bill", "Final BL", "Certificate of Origin", "Insurance Certificate", "Draft BL"]),
	)
	tomorrow = [r for r in export_rules.document_rows(add_days(t, 1)) if r.is_late]
	c.eq("Rule: tomorrow TF-06 and TF-08 Shipping Bills become late too", sorted((r.demo_ref, r.document_type) for r in tomorrow if r.demo_ref != "TF-04"), [("TF-06", "Shipping Bill"), ("TF-08", "Shipping Bill")])


def settings_checks(c, t):
	cfg = export_rules.settings()
	c.eq(
		"Settings values",
		(cfg.gst_export_days, cfg.gst_warning_days, cfg.export_payment_months, str(cfg.rodtep_valid_until)),
		(90, 15, 9, "2026-12-31"),
	)
	s = frappe.get_doc("TrusFarm Export Settings")
	s.gst_warning_days = 9
	s.save()
	frappe.clear_cache(doctype="TrusFarm Export Settings")
	c.eq("Settings drive GST warning (9 days: TF-07 green)", by_ref(gst_tracker({})[1])["TF-07"].color, "green")
	s.gst_export_days = 75
	s.gst_warning_days = 15
	s.save()
	frappe.clear_cache(doctype="TrusFarm Export Settings")
	gst = by_ref(gst_tracker({})[1])
	c.eq("Settings drive GST days (75: TF-07 -5 days, red)", (gst["TF-07"].days_left, gst["TF-07"].color), (-5, "red"))
	s.gst_export_days = 90
	s.export_payment_months = 0
	s.save()
	frappe.clear_cache(doctype="TrusFarm Export Settings")
	refs = by_ref(order_status({})[1])
	c.eq("Settings drive export payment months (0: shipped TF-04/05 overdue)", (refs["TF-04"].money, refs["TF-05"].money), ("Overdue", "Overdue"))
	s.export_payment_months = 9
	s.save()
	frappe.clear_cache(doctype="TrusFarm Export Settings")
	invoices = export_rules.invoices_for_order(frappe.db.get_value("Sales Order", {"demo_ref": "TF-05"}))
	c.eq("RoDTEP still to claim on TF-05 (for the next action)", flt(export_rules.unclaimed_rodtep(invoices)), 25353.0)
	s.gst_warning_days = 120
	try:
		s.save()
		c.true("Settings refuse warning days above export days", False)
	except frappe.ValidationError:
		c.true("Settings refuse warning days above export days", True)
	frappe.db.rollback()
	frappe.clear_cache(doctype="TrusFarm Export Settings")
	c.eq("Settings back to 90 / 15 / 9 after the test", (export_rules.settings().gst_export_days, export_rules.settings().gst_warning_days, export_rules.settings().export_payment_months), (90, 15, 9))


def alert_checks(c):
	emails_before = frappe.db.count("Email Queue")
	logs_before = frappe.db.count("Notification Log")
	result = export_rules.alerts()
	subjects = result["subjects"]
	c.eq("Alerts: 2 late documents", sum(1 for s in subjects if s.startswith("Late document")), 2)
	c.eq("Alerts: 2 overdue payments (TF-03, TF-10)", sum(1 for s in subjects if s.startswith("Overdue payment")), 2)
	c.eq("Alerts: 1 GST warning (TF-07)", sum(1 for s in subjects if s.startswith("GST 0.1%")), 1)
	c.true("Alerts go to users with the alert role", result["users"] and all("System Manager" in frappe.get_roles(u) for u in result["users"]))
	c.eq("Alerts: in-app notifications created", frappe.db.count("Notification Log") - logs_before, result["notifications_created"])
	c.eq("Alerts: type Alert (never emailed)", set(frappe.get_all("Notification Log", filters={"creation": [">=", today()], "subject": ["in", subjects]}, pluck="type")), {"Alert"})
	again = export_rules.alerts()
	c.eq("Alerts: second run the same day adds nothing", again["notifications_created"], 0)
	c.eq("Alerts: no email queued", frappe.db.count("Email Queue") - emails_before, 0)

"""Automated checks for the document tracker (step 3).

Run: bench --site trusfarm.local execute trusfarm_demo.tests.document_tracker_checks.run

Builds temporary Export Shipments (plus a temporary template and document type), checks the
tracker against expected numbers worked out by hand from the sample rules, then deletes
everything it created, also when a check fails. Not a `bench run-tests` suite on purpose: the
Frappe test runner would create _Test records on the demo site.
"""

import frappe
from frappe.utils import add_days, getdate, today

from trusfarm_demo.document_tracker import refresh_late_documents

CUSTOMER = "Lionbay Spice Trading Pte Ltd"
PEANUTS = "Peanuts - Java"
GUAR = "Guar Gum - 99.50% Purity"
TEMP_TEMPLATE = "TEST Minimal Set"
TEMP_DOC_TYPE = "TEST Extra Document"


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


def shipment(item, incoterm, loading, etd):
	return frappe.get_doc(
		{
			"doctype": "Export Shipment",
			"company": "TrusFarm",
			"customer": CUSTOMER,
			"incoterm": incoterm,
			"loading_date": loading,
			"etd": etd,
			"items": [{"item_code": item, "qty": 20}],
		}
	).insert()


def row(doc, document_type):
	return next(r for r in doc.required_documents if r.document_type == document_type)


def run():
	c = Checks()
	created = []
	try:
		# temporary helpers for the "user rows kept" checks
		if not frappe.db.exists("Document Type", TEMP_DOC_TYPE):
			frappe.get_doc({"doctype": "Document Type", "document_name": TEMP_DOC_TYPE, "is_active": 1}).insert()
		created.append(("Document Type", TEMP_DOC_TYPE))
		if not frappe.db.exists("Document Template", TEMP_TEMPLATE):
			frappe.get_doc(
				{
					"doctype": "Document Template",
					"template_name": TEMP_TEMPLATE,
					"is_active": 1,
					"required_documents": [
						{"document_type": "Proforma Invoice", "is_mandatory": 1, "responsible_party": "TrusFarm", "due_basis": "Order Date", "due_offset_days": 0}
					],
				}
			).insert()
		created.append(("Document Template", TEMP_TEMPLATE))

		# 1. template filling: peanuts, CIF -> all 15 rows apply
		L, E = add_days(today(), 20), add_days(today(), 23)
		s = shipment(PEANUTS, "CIF", L, E)
		created.insert(0, ("Export Shipment", s.name))
		types = [r.document_type for r in s.required_documents]
		c.eq("Default template set", s.document_template, "Agri Export Set")
		c.eq("Peanuts + CIF: rows filled", len(types), 15)
		c.true("Peanuts + CIF: Aflatoxin and Insurance included", "Aflatoxin Certificate" in types and "Insurance Certificate" in types)
		c.eq("Mandatory rows", sum(r.is_mandatory for r in s.required_documents), 14)
		c.eq("Responsible party: Phytosanitary", row(s, "Phytosanitary Certificate").responsible_party, "CHA")
		c.eq("Responsible party: Draft BL", row(s, "Draft BL").responsible_party, "Forwarder")
		c.eq("Due: Proforma = order date (today, no SO)", getdate(row(s, "Proforma Invoice").due_date), getdate(today()))
		c.eq("Due: Lab Test = loading - 5", getdate(row(s, "Lab Test Report").due_date), getdate(add_days(L, -5)))
		c.eq("Due: Shipping Instructions = loading - 3", getdate(row(s, "Shipping Instructions").due_date), getdate(add_days(L, -3)))
		c.eq("Due: VGM = loading date", getdate(row(s, "VGM Declaration").due_date), getdate(L))
		c.eq("Due: Shipping Bill = loading + 1", getdate(row(s, "Shipping Bill").due_date), getdate(add_days(L, 1)))
		c.eq("Due: Phytosanitary = ETD - 1", getdate(row(s, "Phytosanitary Certificate").due_date), getdate(add_days(E, -1)))
		c.eq("Due: Final BL = ETD + 5", getdate(row(s, "Final BL").due_date), getdate(add_days(E, 5)))
		c.eq("Due: Certificate of Origin = ETD + 7", getdate(row(s, "Certificate of Origin").due_date), getdate(add_days(E, 7)))
		c.eq("Due: Payment Advice has no date", row(s, "Payment Advice / eBRC").due_date, None)
		c.eq("New shipment: status Pending", s.document_status, "Pending")
		c.eq("New shipment: 14 pending, 0 late", (s.documents_pending, s.documents_late), (14, 0))

		# guar gum, FOB -> no aflatoxin, phyto, fumigation, insurance
		g = shipment(GUAR, "FOB", L, E)
		created.insert(0, ("Export Shipment", g.name))
		gtypes = {r.document_type for r in g.required_documents}
		c.eq("Guar + FOB: rows filled", len(gtypes), 11)
		c.true(
			"Guar + FOB: rule rows left out",
			not gtypes & {"Aflatoxin Certificate", "Phytosanitary Certificate", "Fumigation Certificate", "Insurance Certificate"},
		)

		# 2. user changes, then a date change: only untouched Pending rows move
		row(s, "Draft BL").due_date = add_days(L, 10)  # changed by hand
		row(s, "Lab Test Report").tracker_status = "Draft Received"
		row(s, "Commercial Invoice").attachment = "/private/files/test-commercial-invoice.pdf"
		s.append("required_documents", {"document_type": TEMP_DOC_TYPE, "is_mandatory": 0, "note": "added by a user"})
		s.save()
		c.eq("Draft Received stamps Received On", getdate(row(s, "Lab Test Report").received_on), getdate(today()))
		s.loading_date = add_days(L, 3)
		s.save()
		c.eq("Date change moves untouched Pending row", getdate(row(s, "Packing List").due_date), getdate(add_days(L, 1)))
		c.eq("Date change keeps hand-set due date", getdate(row(s, "Draft BL").due_date), getdate(add_days(L, 10)))
		c.eq("Date change keeps non-Pending row", getdate(row(s, "Lab Test Report").due_date), getdate(add_days(L, -5)))
		c.eq("ETD rows unchanged by loading change", getdate(row(s, "Final BL").due_date), getdate(add_days(E, 5)))

		# 3. template change: untouched rows go, user rows and rows with files stay
		s.document_template = TEMP_TEMPLATE
		s.save()
		kept = sorted(r.document_type for r in s.required_documents)
		c.eq(
			"Template change keeps only changed rows + new template rows",
			kept,
			sorted(["Proforma Invoice", "Draft BL", "Lab Test Report", "Commercial Invoice", TEMP_DOC_TYPE]),
		)
		c.eq("Kept row with file keeps its file", row(s, "Commercial Invoice").attachment, "/private/files/test-commercial-invoice.pdf")
		c.eq("User-added row kept", row(s, TEMP_DOC_TYPE).note, "added by a user")
		s.document_template = "Agri Export Set"
		s.save()
		c.eq("Back to Agri set: rows refilled, nothing duplicated", len(s.required_documents), 16)
		c.eq("Back to Agri set: hand-set due date survives", getdate(row(s, "Draft BL").due_date), getdate(add_days(L, 10)))
		c.eq("Back to Agri set: Draft Received survives", row(s, "Lab Test Report").tracker_status, "Draft Received")

		# 4. late count: guar gum shipment with dates in the past
		g.loading_date, g.etd = add_days(today(), -10), add_days(today(), -8)
		g.save()
		late_expected = ["Lab Test Report", "Commercial Invoice", "Packing List", "Shipping Instructions", "VGM Declaration", "Shipping Bill", "Draft BL", "Final BL", "Certificate of Origin"]
		c.eq("Late count (9: all mandatory due before today)", g.documents_late, len(late_expected))
		c.eq("Proforma due today is not late", g.documents_pending - g.documents_late, 1)
		c.true("Summary names late documents and who sends them", "9 late" in g.document_summary and "Lab Test Report (Test Lab" in g.document_summary, g.document_summary)
		c.eq("Past dates: status Pending", g.document_status, "Pending")

		# 5. each document status
		row(g, "Lab Test Report").tracker_status = "Final Received"
		g.save()
		c.eq("One received: Partly Received", (g.document_status, g.documents_pending, g.documents_late), ("Partly Received", 9, 8))
		for r in g.required_documents:
			if r.is_mandatory:
				r.tracker_status = "Checked" if r.document_type == "Draft BL" else "Final Received"
		g.save()
		c.eq("All received (Draft BL only Checked): Complete", (g.document_status, g.documents_pending, g.documents_late), ("Complete", 0, 0))
		for r in g.required_documents:
			if r.is_mandatory and r.document_type != "Draft BL":
				r.tracker_status = "Sent to Buyer"
		g.save()
		c.eq("All sent (Draft BL excepted): Sent to Buyer", g.document_status, "Sent to Buyer")
		c.eq("Sent to Buyer stamps Sent On", getdate(row(g, "Final BL").sent_on), getdate(today()))
		c.eq("Summary when complete", g.document_summary, "10 of 10 received")

		# 6. daily job: leaves up-to-date shipments alone, refreshes ones that became late
		c.eq("Daily job: nothing to refresh today", refresh_late_documents([s.name, g.name]), [])
		from trusfarm_demo import document_tracker

		future = add_days(today(), 30)
		real_today = document_tracker.today
		document_tracker.today = lambda: future  # 30 days pass
		try:
			before = frappe.db.get_value("Export Shipment", s.name, "documents_late")
			updated = refresh_late_documents([s.name, g.name])
			s.reload()
			expected = sum(1 for r in s.required_documents if document_tracker.is_late(r, future))
		finally:
			document_tracker.today = real_today
		c.eq("Daily job after 30 days: refreshes the open shipment only", updated, [s.name])
		c.true("Daily job after 30 days: late count rises and matches rows", s.documents_late == expected and expected > before, f"before {before}, now {s.documents_late}, rows say {expected}")
	except Exception:
		frappe.log_error(title="Document tracker checks crashed")
		import traceback

		traceback.print_exc()
		c.true("Checks ran to the end", False, "crashed, see traceback above")
	finally:
		frappe.db.rollback()
		for doctype, name in created:
			if frappe.db.exists(doctype, name):
				frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
		frappe.db.commit()
		leftovers = [name for doctype, name in created if frappe.db.exists(doctype, name)]
		c.true("Temporary records deleted", not leftovers, f"left: {leftovers}")
	return c.report()

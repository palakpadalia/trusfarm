"""Document tracker on Export Shipment.

exim has a Document Template link and a Required Documents table on Export Shipment, but
nothing fills the table or tracks its rows. This module does, from the validate hook:

- fill the table from the template when the shipment is created or its template changes,
  keeping every row a user has changed, added, or attached a file to;
- move due dates when the shipment's dates change, only on Pending rows whose due date
  still matches what the template set;
- stamp Received On / Sent On, and work out Document Status, Documents Pending,
  Documents Late and a one-line summary.

A daily job re-saves open shipments so documents that became late overnight are counted.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cstr, formatdate, getdate, today

RECEIVED = ("Final Received", "Sent to Buyer")
DRAFT_BL = "Draft BL"
OPEN_DOCUMENT_STATUSES = ("Pending", "Partly Received")
# shipment fields a due date can be based on
DATE_FIELDS = ("sales_order", "proforma_invoice_date", "loading_date", "etd")


def on_validate(doc, method=None):
	if doc.is_new() and not doc.document_template and frappe.db.exists("Document Template", "Agri Export Set"):
		doc.document_template = "Agri Export Set"

	if doc.document_template and (doc.is_new() or doc.has_value_changed("document_template")):
		fill_from_template(doc)
	elif any(doc.has_value_changed(field) for field in DATE_FIELDS):
		refresh_due_dates(doc)

	stamp_dates(doc)
	set_document_status(doc)


# --- filling ---


def item_groups(doc):
	codes = {row.item_code for row in doc.get("items") or [] if row.item_code}
	if not codes:
		return set()
	return set(frappe.get_all("Item", filters={"name": ["in", list(codes)]}, pluck="item_group"))


def split(value):
	return {part.strip() for part in cstr(value).split(",") if part.strip()}


def applies(rule, incoterm, groups):
	only_incoterms = split(rule.get("only_for_incoterms"))
	if only_incoterms and incoterm not in only_incoterms:
		return False
	only_groups = split(rule.get("only_for_item_groups"))
	if only_groups and not (groups & only_groups):
		return False
	not_groups = split(rule.get("not_for_item_groups"))
	if not_groups and groups and groups <= not_groups:
		return False
	return True


def base_date(doc, basis):
	if basis == "Loading Date":
		return doc.loading_date
	if basis == "ETD":
		return doc.etd
	if basis == "Order Date":
		if doc.sales_order:
			return frappe.db.get_value("Sales Order", doc.sales_order, "transaction_date")
		return doc.proforma_invoice_date or getdate(doc.creation or today())
	return None  # After Payment: no date until the payment is known


def due_date_for(doc, rule):
	date = base_date(doc, rule.get("due_basis"))
	return add_days(date, rule.get("due_offset_days") or 0) if date else None


def same_date(a, b):
	return (getdate(a) if a else None) == (getdate(b) if b else None)


def is_untouched(row):
	"""True only for a template row nobody has worked on: still Pending, no file, no note,
	no person, no dates, and party, mandatory flag and due date as the template set them."""
	if not row.get("auto_template"):
		return False
	if (row.get("tracker_status") or "Pending") != "Pending":
		return False
	if any(row.get(f) for f in ("attachment", "final_document", "note", "responsible_person", "received_on", "sent_on")):
		return False
	return (
		cstr(row.get("responsible_party")) == cstr(row.get("auto_responsible_party"))
		and int(row.get("is_mandatory") or 0) == int(row.get("auto_is_mandatory") or 0)
		and same_date(row.get("due_date"), row.get("auto_due_date"))
	)


def set_from_rule(doc, row, rule, template):
	due = due_date_for(doc, rule)
	row.update(
		{
			"responsible_party": rule.responsible_party,
			"is_mandatory": rule.is_mandatory,
			"due_date": due,
			"document_template": template,
			"auto_template": template,
			"auto_responsible_party": rule.responsible_party,
			"auto_is_mandatory": rule.is_mandatory,
			"auto_due_date": due,
		}
	)


def fill_from_template(doc):
	template = frappe.get_doc("Document Template", doc.document_template)
	groups = item_groups(doc)
	wanted = {rule.document_type: rule for rule in template.required_documents if applies(rule, doc.incoterm, groups)}

	kept = []
	for row in doc.get("required_documents") or []:
		if is_untouched(row):
			if row.document_type not in wanted:
				continue  # an untouched row the new template does not need
			set_from_rule(doc, row, wanted[row.document_type], template.name)
		kept.append(row)

	present = {row.document_type for row in kept}
	doc.set("required_documents", kept)
	for document_type, rule in wanted.items():
		if document_type in present:
			continue
		row = doc.append("required_documents", {"document_type": document_type, "tracker_status": "Pending"})
		set_from_rule(doc, row, rule, template.name)
	for idx, row in enumerate(doc.required_documents, 1):
		row.idx = idx


def refresh_due_dates(doc):
	rules = {}
	for row in doc.get("required_documents") or []:
		if not row.get("auto_template") or (row.get("tracker_status") or "Pending") != "Pending":
			continue
		if not same_date(row.get("due_date"), row.get("auto_due_date")):
			continue  # changed by hand
		if row.auto_template not in rules:
			if not frappe.db.exists("Document Template", row.auto_template):
				continue
			rules[row.auto_template] = {
				r.document_type: r for r in frappe.get_doc("Document Template", row.auto_template).required_documents
			}
		rule = rules[row.auto_template].get(row.document_type)
		if rule:
			due = due_date_for(doc, rule)
			row.due_date = due
			row.auto_due_date = due


# --- status ---


def stamp_dates(doc):
	for row in doc.get("required_documents") or []:
		if not row.get("tracker_status"):
			row.tracker_status = "Pending"
		if row.tracker_status != "Pending" and not row.get("received_on"):
			row.received_on = today()
		if row.tracker_status == "Sent to Buyer" and not row.get("sent_on"):
			row.sent_on = today()


def is_received(row):
	return row.get("tracker_status") in RECEIVED or (row.document_type == DRAFT_BL and row.get("tracker_status") == "Checked")


def is_late(row, on_date=None):
	on_date = getdate(on_date or today())
	return bool(row.get("is_mandatory") and not is_received(row) and row.get("due_date") and getdate(row.due_date) < on_date)


def set_document_status(doc):
	mandatory = [row for row in doc.get("required_documents") or [] if row.get("is_mandatory")]
	received = [row for row in mandatory if is_received(row)]
	late = [row for row in mandatory if is_late(row)]

	if not mandatory or not received:
		status = "Pending"
	elif len(received) < len(mandatory):
		status = "Partly Received"
	elif all(row.tracker_status == "Sent to Buyer" or row.document_type == DRAFT_BL for row in mandatory):
		status = "Sent to Buyer"
	else:
		status = "Complete"

	doc.document_status = status
	doc.documents_pending = len(mandatory) - len(received)
	doc.documents_late = len(late)
	doc.document_summary = summary(mandatory, received, late)


def summary(mandatory, received, late):
	if not mandatory:
		return ""
	text = _("{0} of {1} received").format(len(received), len(mandatory))
	if not late:
		return text
	who = []
	for row in late:
		person = row.get("responsible_person")
		party = row.get("responsible_party") or _("no one set")
		who.append(
			_("{0} ({1}, due {2})").format(row.document_type, f"{party}: {person}" if person else party, formatdate(row.due_date, "d MMM"))
		)
	return _("{0}, {1} late: {2}").format(text, len(late), "; ".join(who))


# --- daily job ---


def refresh_late_documents(names=None):
	"""Re-save open shipments whose late count is out of date (documents become late as days pass)."""
	filters = {"document_status": ["in", OPEN_DOCUMENT_STATUSES]}
	if names:
		filters["name"] = ["in", names]
	updated = []
	for name in frappe.get_all("Export Shipment", filters=filters, pluck="name"):
		doc = frappe.get_doc("Export Shipment", name)
		mandatory = [row for row in doc.required_documents if row.get("is_mandatory")]
		if sum(1 for row in mandatory if is_late(row)) == (doc.documents_late or 0):
			continue
		try:
			doc.save(ignore_permissions=True)
			updated.append(name)
		except Exception:
			frappe.log_error(title=f"Document tracker: could not refresh {name}")
	frappe.db.commit()
	return updated

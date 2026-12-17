"""Fix for exim's BRC Management part payments.

exim's `get_payment_entry_amount` (exim/exim/doctype/brc_management/brc_management.py) sums the
allocated amount of every submitted Payment Entry on the invoice, without filtering by the
Payment Entry chosen in the row, and the form script sends only the invoice. So an advance plus a
balance gives each row the full invoice amount, and the receipts are counted twice.

Here each row is set to what its own Payment Entry allocated to this invoice. It runs before
exim's validate (and before an update after submit), so exim's totals, checks and status see the
corrected rows. exim's files are not changed.
"""

import frappe
from frappe.utils import flt


@frappe.whitelist()
def payment_allocation(invoice, voucher_type, voucher_no):
	"""What one Payment Entry allocated to one Sales Invoice, in the invoice's party currency, and
	that amount in company currency at the Payment Entry's exchange rate."""
	frappe.has_permission("BRC Management", "read", throw=True)
	if voucher_type != "Payment Entry" or not (invoice and voucher_no):
		return None
	row = frappe.db.sql(
		"""select sum(per.allocated_amount), pe.source_exchange_rate
		from `tabPayment Entry Reference` per
		join `tabPayment Entry` pe on pe.name = per.parent
		where per.parent = %s and per.reference_doctype = 'Sales Invoice' and per.reference_name = %s
			and pe.docstatus = 1
		group by pe.name""",
		(voucher_no, invoice),
	)
	if not row:
		return {"paid_amount": 0, "total_allocated_amount": 0}
	allocated, rate = flt(row[0][0]), flt(row[0][1]) or 1
	return {"paid_amount": allocated, "total_allocated_amount": flt(allocated * rate, 2)}


def set_row_amounts(doc, method=None):
	"""BRC Management before_validate / before_update_after_submit."""
	for row in doc.get("brc_payment") or []:
		amounts = payment_allocation(doc.invoice_no, row.voucher_type, row.voucher_no)
		if amounts is None:
			continue
		row.paid_amount = amounts["paid_amount"]
		row.total_allocated_amount = amounts["total_allocated_amount"]
	if method == "before_update_after_submit":
		# exim recomputes totals only in validate, which does not run on an update after submit
		doc.cal_total()

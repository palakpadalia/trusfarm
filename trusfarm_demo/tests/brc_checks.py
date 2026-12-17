"""Test for the BRC part-payment fix (trusfarm_demo.brc_fix).

Run: bench --site trusfarm.local execute trusfarm_demo.tests.brc_checks.run

A temporary USD export invoice of 37,100 is paid by an advance of 11,130 and a balance of
25,970. exim's own lookup gives each row the full 37,100; with the fix each row gets its own
payment and the BRC completes at 37,100. Everything is rolled back afterwards.
"""

import frappe
from frappe.utils import flt, today

from trusfarm_demo.tests.step4_checks import Checks

CUSTOMER = "Lionbay Spice Trading Pte Ltd"
ITEM = "Cumin Seeds - Singapore Quality"


def payment(invoice, amount, ref):
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	pe = get_payment_entry("Sales Invoice", invoice, party_amount=amount, bank_account="EEFC USD Account - TF")
	pe.reference_no, pe.reference_date = ref, today()
	pe.insert()
	pe.submit()
	return pe


def run():
	c = Checks()
	try:
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"customer": CUSTOMER,
				"company": "TrusFarm",
				"currency": "USD",
				"conversion_rate": 90,
				"set_posting_time": 1,
				"posting_date": today(),
				"is_export_with_gst": 0,
				"items": [{"item_code": ITEM, "qty": 14, "rate": 2650, "uom": "MT"}],
			}
		).insert()
		si.submit()
		advance, balance = payment(si.name, 11130, "TEST-ADV"), payment(si.name, 25970, "TEST-BAL")

		from exim.exim.doctype.brc_management.brc_management import get_payment_entry_amount

		from trusfarm_demo.brc_fix import payment_allocation

		exim_value = flt(get_payment_entry_amount(si.name, "Payment Entry")[0].allocated_amount)
		c.eq("exim lookup (the bug): full invoice for any payment", exim_value, 37100.0)
		c.eq("Fix: advance row", flt(payment_allocation(si.name, "Payment Entry", advance.name)["paid_amount"]), 11130.0)
		c.eq("Fix: balance row", flt(payment_allocation(si.name, "Payment Entry", balance.name)["paid_amount"]), 25970.0)
		c.eq("Fix: INR value at the payment's rate", flt(payment_allocation(si.name, "Payment Entry", advance.name)["total_allocated_amount"]), 1001700.0)

		brc = frappe.get_doc("BRC Management", frappe.db.get_value("BRC Management", {"invoice_no": si.name}))
		brc.set("shipping_bill_details", [{"shipping_bill": "TEST-SB-1", "shipping_date": today(), "shipping_bill_amount": 37100}])
		for pe in (advance, balance):
			# what exim's form would have filled: the full invoice amount on each row
			brc.append("brc_payment", {"voucher_type": "Payment Entry", "voucher_no": pe.name, "paid_amount": 37100, "brc_amount": flt(pe.paid_amount), "brc_no": f"BRC-{pe.reference_no}", "brc_date": today()})
		brc.save()
		c.eq("BRC rows after save", [flt(r.paid_amount) for r in brc.brc_payment], [11130.0, 25970.0])
		c.eq("BRC total receipts", flt(brc.total_payment_receipt), 37100.0)
		brc.submit()
		c.eq("BRC status", frappe.db.get_value("BRC Management", brc.name, "status"), "Completed")
	except Exception:
		import traceback

		traceback.print_exc()
		c.true("Checks ran to the end", False, "crashed, see traceback above")
	finally:
		frappe.db.rollback()
		c.true("Rolled back", not frappe.db.exists("Payment Entry", {"reference_no": "TEST-ADV"}))
	return c.report()

import frappe
from frappe import _
from frappe.utils import flt

MIN_ORDER_MT = 5


def warn_below_minimum_order(doc, method=None):
	"""Warn, never block, when a Quotation line is under the minimum order quantity."""
	short = [row for row in doc.items if row.stock_uom == "MT" and flt(row.stock_qty) < MIN_ORDER_MT]
	if not short:
		return
	lines = "".join(
		"<li>{0}</li>".format(_("Row {0}: {1}, {2} MT").format(row.idx, frappe.bold(row.item_code), flt(row.stock_qty, 3)))
		for row in short
	)
	frappe.msgprint(
		_("The minimum order is {0} MT. These lines are below it:").format(MIN_ORDER_MT) + f"<ul>{lines}</ul>",
		title=_("Below minimum order"),
		indicator="orange",
	)

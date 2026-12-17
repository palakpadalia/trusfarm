import frappe


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def supplier_quotations_for_item(doctype, txt, searchfield, start, page_len, filters):
	"""Submitted Supplier Quotations that quote the given item, newest first."""
	item_code = (filters or {}).get("item_code")
	return frappe.db.sql(
		"""select distinct sq.name, sq.supplier, sq.transaction_date
		from `tabSupplier Quotation` sq
		join `tabSupplier Quotation Item` sqi on sqi.parent = sq.name
		where sq.docstatus = 1
			and (%(item_code)s is null or sqi.item_code = %(item_code)s)
			and (sq.name like %(txt)s or sq.supplier like %(txt)s)
		order by sq.transaction_date desc, sq.name desc
		limit %(start)s, %(page_len)s""",
		{"item_code": item_code, "txt": f"%{txt}%", "start": start, "page_len": page_len},
	)

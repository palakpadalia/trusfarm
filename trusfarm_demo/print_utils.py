"""Data for the three export print formats (Proforma, Commercial Invoice, Packing List).

The Jinja templates call `export_print_context(doc)` and only lay things out. Every value
here is optional: a missing value comes back empty, and the template leaves out its label.
Never returns supplier rates, costs or margins.
"""

import base64
import os

import frappe
from frappe.utils import flt, getdate, money_in_words
from frappe.utils import formatdate as _formatdate

LOGO_FILE = "public/images/trusfarm-logo.png"


def formatdate(value, fmt=None):
	# non-breaking hyphens: a printed date never splits across two lines
	return _formatdate(value, fmt).replace("-", "\u2011")
DEFAULT_PACKING = "25 kg PP Bag"


def export_print_context(doc):
	company = frappe.get_cached_doc("Company", doc.company)
	shipment = frappe.get_doc("Export Shipment", doc.export_shipment) if doc.get("export_shipment") else None
	date = doc.get("posting_date") or doc.get("transaction_date")
	ship = shipping(doc, shipment)
	return frappe._dict(
		shipping_cells=[
			(label, value)
			for label, value in (
				("Pre-carriage by", ship.pre_carriage),
				("Place of receipt", ship.place_of_receipt),
				("Port of loading", ship.port_of_loading),
				("Port of discharge", ship.port_of_discharge),
				("Final destination", ship.final_destination),
				("Country of origin", ship.country_of_origin),
				("Country of destination", ship.country_of_destination),
				("Vessel / voyage", ship.vessel),
				("Bill of lading", ship.bl),
				("Shipping bill", ship.shipping_bill),
				("Shipment period", doc.get("shipment_period")),
				("Packing", doc.get("packing_details")),
			)
			if value
		],
		logo=logo_data_uri(),
		exporter=exporter(doc, company),
		buyer=buyer(doc),
		notify_party=(shipment.notify_party_address or "").strip() if shipment else "",
		number=doc.name,
		date=formatdate(date, "dd-MM-yyyy") if date else "",
		buyer_order=(doc.get("po_no") or "") + (f" dated {formatdate(doc.po_date, 'dd-MM-yyyy')}" if doc.get("po_no") and doc.get("po_date") else ""),
		valid_till=formatdate(doc.valid_till, "dd-MM-yyyy") if doc.get("valid_till") else "",
		incoterm=incoterm(doc),
		shipping=ship,
		containers=containers(doc, shipment),
		marks=(doc.get("marks_and_no") or "").strip(),
		lines=items(doc),
		currency=doc.currency,
		total_qty=flt(sum(flt(r.get("stock_qty") or r.qty) for r in doc.items), 3),
		total=doc.get("rounded_total") or doc.grand_total,
		in_words=doc.get("in_words") or money_in_words(doc.get("rounded_total") or doc.grand_total, doc.currency),
		payment_terms=payment_terms(doc),
		bank=bank(doc),
		lut=lut_statement(doc, date),
		packing=packing_totals(doc),
		packing_note=doc.get("packing_details") or "",
		shipment_period=doc.get("shipment_period") or "",
	)


def logo_data_uri():
	# embedded so the PDF engine never has to fetch it over the network
	# os.path.join, not get_app_path(app, file): get_app_path scrubs "-" in the file name to "_"
	path = os.path.join(frappe.get_app_path("trusfarm_demo"), LOGO_FILE)
	if not os.path.exists(path):
		return ""
	with open(path, "rb") as f:
		return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def address_lines(name):
	if not name or not frappe.db.exists("Address", name):
		return []
	a = frappe.get_cached_doc("Address", name)
	city_line = " ".join(filter(None, [a.city, a.pincode]))
	region = ", ".join(filter(None, [a.state if a.state and a.state != a.city else "", a.country]))
	return [line for line in [a.address_line1, a.address_line2, city_line, region] if line]


def company_address(doc):
	if doc.get("company_address"):
		return doc.company_address
	links = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Address", "link_doctype": "Company", "link_name": doc.company},
		pluck="parent",
	)
	return links[0] if links else None


def exporter(doc, company):
	return frappe._dict(
		name=company.company_name,
		address=address_lines(company_address(doc)),
		gstin=doc.get("company_gstin") or company.get("gstin") or "",
		iec=company.get("iec_code") or "",
		email=company.get("email") or "",
		phone=company.get("phone_no") or "",
	)


def buyer(doc):
	name = doc.get("customer_name") or doc.get("party_name") or doc.get("customer") or ""
	address = doc.get("customer_address")
	if not address:
		party = doc.get("customer") or (doc.get("party_name") if doc.get("quotation_to") == "Customer" else None)
		if party:
			address = frappe.db.get_value("Customer", party, "customer_primary_address")
	return frappe._dict(name=name, address=address_lines(address))


def incoterm(doc):
	term = doc.get("incoterm") or doc.get("shipping_terms") or ""
	place = doc.get("named_place") or ""
	return " ".join(filter(None, [term, place]))


def shipping(doc, shipment):
	def first(*values):
		return next((v for v in values if v), "")

	vessel = first(doc.get("vessel_no"), shipment and shipment.vessel_name)
	return frappe._dict(
		pre_carriage=doc.get("pre_carriage_by") or "",
		place_of_receipt=doc.get("place_of_precarrier") or "",
		port_of_loading=first(doc.get("port_of_loading"), shipment and shipment.port_of_loading),
		port_of_discharge=first(doc.get("port_of_discharge"), shipment and shipment.port_of_discharge),
		final_destination=first(doc.get("final_destination"), shipment and shipment.final_destination),
		country_of_origin=first(doc.get("country_of_origin"), "India"),
		country_of_destination=first(doc.get("country_of_destination"), shipment and shipment.country_of_destination),
		vessel=vessel,
		bl=" ".join(filter(None, [doc.get("bl_no"), formatdate(doc.bl_date, "dd-MM-yyyy") if doc.get("bl_date") else ""])),
		shipping_bill=" ".join(
			filter(None, [doc.get("shipping_bill_number"), formatdate(doc.shipping_bill_date, "dd-MM-yyyy") if doc.get("shipping_bill_date") else ""])
		),
	)


def containers(doc, shipment):
	out = []
	for row in doc.get("container_detail") or []:
		seals = ", ".join(filter(None, [row.get("shipping_line_seal_no"), row.get("self_seal_no"), row.get("custom_seal_no")]))
		out.append(frappe._dict(number=row.container_no, size=row.get("size") or "", seal=seals))
	if not out and shipment:
		for row in shipment.containers:
			out.append(frappe._dict(number=row.container, size=row.get("container_type") or "", seal=row.get("seal_no") or ""))
	return [c for c in out if c.number]


def bags_per_unit(item_code):
	factor = frappe.db.get_value("UOM Conversion Detail", {"parent": item_code, "parenttype": "Item", "uom": "Bag"}, "conversion_factor")
	return 1 / flt(factor) if flt(factor) else 0


def bag_weights():
	net, gross = frappe.db.get_value("Packing Master", DEFAULT_PACKING, ["net_weight_per_box", "gross_box_weight"]) or (25, 25.2)
	return flt(net) or 25, flt(gross) or 25.2


def batches(row):
	"""Batch numbers and expiry dates on an invoice line (batch field or serial-and-batch bundle)."""
	names = []
	if row.get("batch_no"):
		names.append(row.batch_no)
	if row.get("serial_and_batch_bundle"):
		names += frappe.get_all(
			"Serial and Batch Entry", filters={"parent": row.serial_and_batch_bundle}, pluck="batch_no", order_by="idx"
		)
	out = []
	for name in dict.fromkeys(n for n in names if n):
		expiry = frappe.db.get_value("Batch", name, "expiry_date")
		out.append(frappe._dict(batch=name, expiry=formatdate(expiry, "dd-MM-yyyy") if expiry else ""))
	return out


def items(doc):
	net_per_bag, gross_per_bag = bag_weights()
	out = []
	for row in doc.items:
		item = frappe.get_cached_doc("Item", row.item_code)
		qty_mt = flt(row.get("stock_qty") or row.qty, 3)
		bags = round(qty_mt * bags_per_unit(row.item_code)) if bags_per_unit(row.item_code) else 0
		out.append(
			frappe._dict(
				description=row.item_name or item.item_name,
				grade=item.get("variety") or "",
				hsn=row.get("gst_hsn_code") or item.get("gst_hsn_code") or "",
				qty_mt=qty_mt,
				uom=row.get("stock_uom") or row.uom,
				rate=flt(row.amount) / qty_mt if qty_mt else flt(row.rate),
				amount=flt(row.amount),
				bags=bags,
				net_kg=flt(qty_mt * flt(item.weight_per_unit or 1000), 2),
				gross_kg=flt(bags * gross_per_bag, 2) if bags else 0,
				batches=batches(row),
			)
		)
	return out


def packing_totals(doc):
	rows = items(doc)
	net_per_bag, gross_per_bag = bag_weights()
	return frappe._dict(
		bag_net=net_per_bag,
		bag_gross=gross_per_bag,
		bags=sum(r.bags for r in rows),
		net_kg=flt(sum(r.net_kg for r in rows), 2),
		gross_kg=flt(sum(r.gross_kg for r in rows), 2),
	)


def payment_terms(doc):
	lines = []
	for row in doc.get("payment_schedule") or []:
		text = row.description or row.payment_term or ""
		if text:
			lines.append(text)
	if not lines and doc.get("payment_terms_template"):
		lines.append(doc.payment_terms_template)
	return lines


def bank(doc):
	name = doc.get("bank_account") or frappe.db.get_value(
		"Bank Account", {"company": doc.company, "is_company_account": 1, "disabled": 0}, "name", order_by="is_default desc, creation"
	)
	if not name:
		return None
	b = frappe.get_cached_doc("Bank Account", name)
	return frappe._dict(
		bank=b.bank,
		account_name=b.account_name,
		account_no=b.bank_account_no or "",
		ifsc=b.ifs_code or "",
		swift=frappe.db.get_value("Bank", b.bank, "swift_number") or "",
		branch=b.branch_address or "",
	)


def lut_statement(doc, date):
	"""LUT line for exports without payment of IGST, if a valid LUT exists on the document date."""
	if doc.get("is_export_with_gst"):
		return ""
	if (doc.get("gst_category") or "") not in ("Overseas", "SEZ"):
		return ""
	lut = frappe.get_all(
		"LUT Detail",
		filters={"valid_up_to": [">=", getdate(date)] if date else ["is", "set"]},
		fields=["lut_no", "date", "valid_up_to"],
		order_by="valid_up_to desc",
		limit=1,
	)
	if not lut:
		return ""
	lut = lut[0]
	return (
		"Supply meant for export under Letter of Undertaking without payment of IGST. "
		f"LUT ARN {lut.lut_no}"
		+ (f" dated {formatdate(lut.date, 'dd-MM-yyyy')}" if lut.date else "")
		+ f", valid up to {formatdate(lut.valid_up_to, 'dd-MM-yyyy')}."
	)


# --- purchase cycle: Request for Quotation, Purchase Order, Goods Receipt Note, Purchase Invoice ---


def purchase_print_context(doc):
	"""Data for the purchase print formats. Amounts are in the document's currency (INR)."""
	company = frappe.get_cached_doc("Company", doc.company)
	date = doc.get("posting_date") or doc.get("transaction_date")
	buyer_party = purchaser(doc, company)
	return frappe._dict(
		logo=logo_data_uri(),
		company=buyer_party,
		exporter=buyer_party,  # the shared signature block reads ctx.exporter.name
		supplier=supplier(doc),
		invited=[r.supplier_name or r.supplier for r in doc.get("suppliers") or []] if not doc.get("vendor") else [],
		delivery=delivery_lines(doc),
		number=doc.name,
		date=formatdate(date, "dd-MM-yyyy") if date else "",
		details=purchase_details(doc),
		lines=purchase_lines(doc),
		taxes=[
			frappe._dict(description=t.description or t.account_head, rate=flt(t.rate), amount=flt(t.base_tax_amount_after_discount_amount or t.tax_amount))
			for t in doc.get("taxes") or []
			if flt(t.tax_amount)
		],
		net_total=flt(doc.get("net_total")),
		total_taxes=flt(doc.get("total_taxes_and_charges")),
		grand_total=flt(doc.get("rounded_total") or doc.get("grand_total")),
		in_words=doc.get("in_words") or (money_in_words(doc.get("rounded_total") or doc.get("grand_total"), doc.get("currency")) if doc.get("grand_total") else ""),
		payment_terms=payment_terms(doc),
		message=doc.get("message_for_supplier") or "",
		terms=doc.get("terms") or "",
		money=money,
	)


def money(value):
	# Indian digit grouping (system number format), no currency symbol
	from frappe.utils import fmt_money

	return fmt_money(flt(value), precision=2)


def purchaser(doc, company):
	address = doc.get("billing_address") or company_address(doc)
	return frappe._dict(
		name=company.company_name,
		address=address_lines(address),
		gstin=doc.get("company_gstin") or company.get("gstin") or "",
		iec="",
		email="",
		phone="",
	)


def supplier(doc):
	# an RFQ goes to several suppliers: only its `vendor` (set when printing for one) addresses it
	name = doc.get("vendor") if doc.doctype == "Request for Quotation" else doc.get("supplier")
	if not name:
		return None
	address = doc.get("supplier_address") or frappe.db.get_value("Supplier", name, "supplier_primary_address")
	return frappe._dict(
		name=doc.get("supplier_name") or frappe.db.get_value("Supplier", name, "supplier_name") or name,
		address=address_lines(address),
		gstin=doc.get("supplier_gstin") or frappe.db.get_value("Supplier", name, "gstin") or "",
	)


def delivery_lines(doc):
	"""Where the goods go: the shipping address, else the warehouse, else the company address."""
	if doc.get("shipping_address"):
		return address_lines(doc.shipping_address)
	warehouse = doc.get("set_warehouse") or next((r.warehouse for r in doc.get("items") or [] if r.get("warehouse")), None)
	if warehouse:
		w = frappe.get_cached_doc("Warehouse", warehouse)
		lines = [w.warehouse_name, w.get("address_line_1"), w.get("address_line_2"), " ".join(filter(None, [w.get("city"), w.get("pin")])), w.get("state")]
		return [line for line in lines if line]
	return address_lines(company_address(doc))


def purchase_details(doc):
	"""Header facts shown as a grid; only filled values."""
	def date_of(field):
		return formatdate(doc.get(field), "dd-MM-yyyy") if doc.get(field) else ""

	orders = sorted({r.purchase_order for r in doc.get("items") or [] if r.get("purchase_order")})
	receipts = sorted({r.purchase_receipt for r in doc.get("items") or [] if r.get("purchase_receipt")})
	cells = [
		("Required by", date_of("schedule_date")),
		("Supplier invoice no.", doc.get("bill_no")),
		("Supplier invoice date", date_of("bill_date")),
		("Payment due", date_of("due_date")),
		("Supplier challan no.", doc.get("supplier_delivery_note")),
		("Against purchase order", ", ".join(orders)),
		("Against goods receipt", ", ".join(receipts)),
		("Transporter", doc.get("transporter_name")),
		("Vehicle no.", doc.get("vehicle_no")),
		("LR no.", " dated ".join(filter(None, [doc.get("lr_no"), date_of("lr_date")])) if doc.get("lr_no") else ""),
		("Place of supply", doc.get("place_of_supply")),
		("Incoterm", incoterm(doc)),
		("Reverse charge", "Yes" if doc.get("is_reverse_charge") else ""),
	]
	return [(label, value) for label, value in cells if value]


def qc_specs(item_code):
	"""The item's quality limits as short text, e.g. 'Moisture (%) max 12'."""
	template = frappe.db.get_value("Item", item_code, "quality_inspection_template")
	if not template:
		return []
	out = []
	for p in frappe.get_all(
		"Item Quality Inspection Parameter",
		filters={"parent": template, "parenttype": "Quality Inspection Template"},
		fields=["specification", "min_value", "max_value", "numeric", "value"],
		order_by="idx",
	):
		if not p.numeric:
			out.append(f"{p.specification}: {p.value}" if p.value else p.specification)
		elif flt(p.min_value) == 0:
			out.append(f"{p.specification} max {p.max_value:g}")
		elif flt(p.max_value) >= 100 and "%" in p.specification:
			out.append(f"{p.specification} min {p.min_value:g}")
		else:
			out.append(f"{p.specification} {p.min_value:g} to {p.max_value:g}")
	return out


def qc_status(name):
	if not name:
		return ""
	status, docstatus = frappe.db.get_value("Quality Inspection", name, ["status", "docstatus"]) or ("", 0)
	return f"{status}" + ("" if docstatus == 1 else " (draft)") if status else ""


def purchase_lines(doc):
	out = []
	for row in doc.get("items") or []:
		item = frappe.get_cached_doc("Item", row.item_code)
		qty_mt = flt(row.get("stock_qty") or row.qty, 3)
		factor = flt(row.get("conversion_factor")) or 1
		received_mt = flt(flt(row.get("received_qty")) * factor, 3)
		rejected_mt = flt(flt(row.get("rejected_qty")) * factor, 3)
		per_bag = bags_per_unit(row.item_code)
		gst_rate = flt(row.get("igst_rate")) or flt(row.get("cgst_rate")) + flt(row.get("sgst_rate"))
		gst_amount = flt(row.get("igst_amount")) + flt(row.get("cgst_amount")) + flt(row.get("sgst_amount"))
		out.append(
			frappe._dict(
				description=row.item_name or item.item_name,
				grade=item.get("variety") or "",
				hsn=row.get("gst_hsn_code") or item.get("gst_hsn_code") or "",
				uom=row.get("stock_uom") or row.uom,
				qty_mt=qty_mt,
				received_mt=received_mt or qty_mt,
				rejected_mt=rejected_mt,
				bags=round(qty_mt * per_bag) if per_bag else 0,
				received_bags=round((received_mt or qty_mt) * per_bag) if per_bag else 0,
				required_by=formatdate(row.schedule_date, "dd-MM-yyyy") if row.get("schedule_date") else "",
				rate=flt(row.get("amount")) / qty_mt if qty_mt and row.get("amount") else flt(row.get("rate")),
				taxable=flt(row.get("taxable_value")) or flt(row.get("amount")),
				gst_rate=gst_rate,
				gst_split="IGST" if flt(row.get("igst_rate")) else ("CGST + SGST" if gst_rate else ""),
				gst_amount=gst_amount,
				batches=batches(row) if row.get("batch_no") or row.get("serial_and_batch_bundle") else [],
				qc=qc_status(row.get("quality_inspection")),
				specs=qc_specs(row.item_code) if item.get("quality_inspection_template") else [],
			)
		)
	return out


def quotation_print_context(doc):
	"""Extra values for the Export Quotation print: the enquiry it answers, the buyer's contact,
	quality limits per item and the bag size. Never returns supplier rates, costs or margins."""
	net_per_bag, _gross = bag_weights()
	lines = items(doc)
	for line, row in zip(lines, doc.items):
		line.specs = qc_specs(row.item_code) if frappe.db.get_value("Item", row.item_code, "quality_inspection_template") else []
	total_mt = sum(flt(r.qty_mt) for r in lines)
	# a 20' container carries about 18 to 20 MT of bagged seeds and spices
	containers = max(1, -(-int(total_mt) // 20)) if total_mt else 0
	return frappe._dict(
		enquiry=doc.get("opportunity") or "",
		contact=doc.get("contact_display") or "",
		contact_email=doc.get("contact_email") or "",
		lines=lines,
		bag=f"{net_per_bag:g} kg" if net_per_bag else "",
		container=f"{containers} x 20' container, full load" if containers else "As agreed",
	)

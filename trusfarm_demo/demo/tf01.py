"""Order TF-01: one full export order from Lead to BRC closed.

Run:   bench --site trusfarm.local execute trusfarm_demo.demo.tf01.run
Check: bench --site trusfarm.local execute trusfarm_demo.demo.tf01_checks.run

Every document is created through normal Frappe documents and the apps' own mapping functions,
and is tagged Demo Ref "TF-01". Safe to run twice: each step first looks for its own document
(by Demo Ref) and only creates what is missing, committing after each step, so a run that stops
part way resumes where it stopped. Dates are days before today and in step order.

Buyer, suppliers and numbers are fictional (see DEMO_PLAN.md).
"""

import frappe
from frappe.utils import add_days, flt, today

REF = "TF-01"
COMPANY = "TrusFarm"
CUSTOMER = "Lionbay Spice Trading Pte Ltd"  # "Merlion Demo Spices" before the rename
ITEM = "Cumin Seeds - Singapore Quality"
QTY = 14
PRICE_USD = 2650
RATE = 90
WAREHOUSE = "Halvad Warehouse - TF"
USD_BANK = "EEFC USD Account - TF"
# supplier A, B, C (renamed from "Demo Agri Traders A/B/C"): rate per MT, transport to port
QUOTES = {
	"Kesarvan Agri Traders": (208500, 0),
	"Saurvali Agri Commodities": (206000, 21000),
	"Gondalika Agro Traders": (204500, 70000),
}
CHOSEN = "Saurvali Agri Commodities"
BATCH = "TF01-CUM-SQ-0001"

# days before today, in step order
D = dict(lead=125, opportunity=123, rfq=122, sq=120, costing=118, quotation=118, so=115, advance=112, po=110,
	receipt=100, invoice=95, loading=82, etd=76, eta=62, dn_si=80, shipping_bill=77, shipped=75, bl=75,
	arrived=60, delivered=55, balance=40, brc=38, rodtep=30)


def day(key):
	return add_days(today(), -D[key])


def log(step, text):
	print(f"{step:>4}  {text}")


def find(doctype, **filters):
	return frappe.db.get_value(doctype, {"demo_ref": REF, **filters}, "name")


def run():
	frappe.flags.demo_ref = REF
	frappe.flags.mute_emails = True
	try:
		for step in STEPS:
			step()
			frappe.db.commit()
	finally:
		frappe.flags.demo_ref = None
	print("\nTF-01 done. Now run the checks.")


# --- 1. Lead, Opportunity, Request for Quotation -------------------------------------------


def step_lead_opportunity_rfq():
	lead = find("Lead")
	if not lead:
		lead = frappe.get_doc(
			{"doctype": "Lead", "first_name": "Wei", "last_name": "Tan", "company_name": CUSTOMER, "email_id": "trade.lionbay@example.com", "country": "Singapore", "company": COMPANY}
		).insert().name
		# the buyer already exists as a customer: link it to the lead (ERPNext marks the lead Converted)
		customer = frappe.get_doc("Customer", CUSTOMER)
		customer.lead_name = lead
		customer.save()
	if frappe.db.get_value("Lead", lead, "status") != "Converted":
		# a lead works out its own status on save; it is Converted once a customer points at it
		frappe.get_doc("Lead", lead).save()
	log("1", f"Lead {lead} ({frappe.db.get_value('Lead', lead, 'status')})")

	opp = find("Opportunity")
	if not opp:
		opp = frappe.get_doc(
			{
				"doctype": "Opportunity", "opportunity_from": "Customer", "party_name": CUSTOMER, "company": COMPANY,
				"transaction_date": day("opportunity"), "currency": "USD", "conversion_rate": RATE,
				"items": [{"item_code": ITEM, "qty": QTY, "uom": "MT", "rate": PRICE_USD}],
			}
		).insert().name
	log("1", f"Opportunity {opp}")

	rfq = find("Request for Quotation")
	if not rfq:
		doc = frappe.get_doc(
			{
				"doctype": "Request for Quotation", "company": COMPANY, "transaction_date": day("rfq"), "schedule_date": day("receipt"),
				"opportunity": opp, "message_for_supplier": "Please quote your best rate per MT for 14 MT, packed in 25 kg PP bags.",
				"suppliers": [{"supplier": s, "send_email": 0} for s in QUOTES],
				"items": [{"item_code": ITEM, "qty": QTY, "uom": "MT", "conversion_factor": 1, "schedule_date": day("receipt"), "warehouse": WAREHOUSE}],
			}
		).insert()
		doc.submit()
		rfq = doc.name
	log("1", f"Request for Quotation {rfq} to {len(QUOTES)} suppliers")


# --- 2. Supplier Quotations -------------------------------------------------------------------


def step_supplier_quotations():
	from erpnext.buying.doctype.request_for_quotation.request_for_quotation import make_supplier_quotation_from_rfq

	rfq = find("Request for Quotation")
	for supplier, (rate, transport) in QUOTES.items():
		name = find("Supplier Quotation", supplier=supplier)
		if not name:
			sq = make_supplier_quotation_from_rfq(rfq, for_supplier=supplier)
			sq.transaction_date = day("sq")
			sq.valid_till = add_days(day("sq"), 15)
			sq.port = None  # left blank on purpose
			for row in sq.items:
				row.rate = rate
			if transport:
				sq.append("port_charges", {"charge_type": "Transport to Port", "amount": transport, "remarks": "Transport to Mundra"})
			sq.insert()
			sq.submit()
			name = sq.name
		log("2", f"Supplier Quotation {name}: {supplier}, INR {rate:,}/MT, transport {transport:,}")


# --- 3. Export Costing, Quotation, Sales Order ---------------------------------------------------


def step_costing_quotation_order():
	from erpnext.selling.doctype.quotation.quotation import make_sales_order

	from trusfarm_demo.trusfarm_export.doctype.export_costing.export_costing import make_from_opportunity, make_quotation

	costing = find("Export Costing")
	if not costing:
		doc = make_from_opportunity(find("Opportunity"), find("Supplier Quotation", supplier=CHOSEN), ITEM)
		doc.update({"posting_date": day("costing"), "cha_port_charges": 45000, "freight_usd": 600, "insurance_usd": 60, "selling_rate_usd": PRICE_USD, "exchange_rate": RATE})
		doc.insert()
		costing = doc.name
	log("3", f"Export Costing {costing}")

	quotation = find("Quotation")
	if not quotation:
		q = make_quotation(costing)
		q.update(
			{
				"transaction_date": day("quotation"),
				"valid_till": None,  # a backdated quote with a validity date in the past cannot become an order
				"incoterm": "CIF", "named_place": "Singapore",
				"port_of_loading": "Mundra", "port_of_discharge": "Singapore", "final_destination": "Singapore",
				"country_of_destination": "Singapore", "shipment_period": "Within 30 days of advance",
				"marks_and_no": "LIONBAY / SINGAPORE / CUMIN SQ", "payment_terms_template": "30% Advance, 70% Against BL",
			}
		)
		q.insert()
		q.submit()
		quotation = q.name
	log("3", f"Quotation {quotation}")

	so = find("Sales Order")
	if not so:
		doc = make_sales_order(quotation)
		doc.update({"transaction_date": day("so"), "delivery_date": day("loading"), "po_no": "LB/PO/2026/117", "po_date": day("so")})
		for row in doc.items:
			row.delivery_date = day("loading")
		doc.insert()
		doc.submit()
		so = doc.name
	log("3", f"Sales Order {so}: USD {frappe.db.get_value('Sales Order', so, 'grand_total'):,.2f}")


# --- 4. Advance ---------------------------------------------------------------------------------


def step_advance():
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	pe = find("Payment Entry", reference_no="TF01-ADV")
	if not pe:
		doc = get_payment_entry("Sales Order", find("Sales Order"), party_amount=11130, bank_account=USD_BANK)
		doc.update({"posting_date": day("advance"), "reference_no": "TF01-ADV", "reference_date": day("advance"), "mode_of_payment": "Wire Transfer"})
		doc.insert()
		doc.submit()
		pe = doc.name
	log("4", f"Advance Payment Entry {pe}: USD 11,130")


# --- 5. Purchase ------------------------------------------------------------------------------


def step_purchase():
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
	from erpnext.controllers.accounts_controller import get_taxes_and_charges
	from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

	po = find("Purchase Order")
	if not po:
		# Built from the chosen quotation like ERPNext's make_purchase_order does (each line keeps
		# its supplier_quotation link), but not through it: that mapper refuses a quotation whose
		# validity ended before *today*, which every backdated demo quotation has.
		sq = frappe.get_doc("Supplier Quotation", find("Supplier Quotation", supplier=CHOSEN))
		# each line also carries its Sales Order line, as ERPNext's own "Purchase Order from Sales
		# Order" does, so every purchase can be traced to the export order it was bought for
		so = frappe.get_doc("Sales Order", find("Sales Order"))
		so_rows = {r.item_code: r.name for r in so.items}
		doc = frappe.get_doc(
			{
				"doctype": "Purchase Order", "company": COMPANY, "supplier": sq.supplier, "transaction_date": day("po"),
				"schedule_date": day("receipt"), "set_warehouse": WAREHOUSE, "taxes_and_charges": "Input GST In-state - TF",
				"items": [
					{"item_code": r.item_code, "qty": r.qty, "uom": r.uom, "conversion_factor": r.conversion_factor, "rate": r.rate,
					 "schedule_date": day("receipt"), "warehouse": WAREHOUSE, "supplier_quotation": sq.name, "supplier_quotation_item": r.name,
					 "sales_order": so.name, "sales_order_item": so_rows[r.item_code]}
					for r in sq.items
				],
			}
		)
		# the form loads the template's rows when it is picked; the item's 0.1% template sets the rate
		doc.set("taxes", get_taxes_and_charges("Purchase Taxes and Charges Template", "Input GST In-state - TF"))
		doc.insert()
		doc.submit()
		po = doc.name
	log("5", f"Purchase Order {po} to {CHOSEN}")

	if not frappe.db.exists("Batch", BATCH):
		frappe.get_doc(
			{"doctype": "Batch", "batch_id": BATCH, "item": ITEM, "manufacturing_date": add_days(day("receipt"), -2), "expiry_date": add_days(day("receipt"), 728)}
		).insert()

	pr = find("Purchase Receipt")
	if not pr:
		doc = make_purchase_receipt(po)
		doc.update({"posting_date": day("receipt"), "set_posting_time": 1, "supplier_delivery_note": "SAC/DC/0457", "transporter_name": "Halvadi Roadways", "vehicle_no": "GJ36T4417", "lr_no": "HR-88213", "lr_date": day("receipt")})
		for row in doc.items:
			row.update({"use_serial_batch_fields": 1, "batch_no": BATCH, "warehouse": WAREHOUSE})
		doc.insert()
		pr = doc.name
	log("5", f"Purchase Receipt {pr} with batch {BATCH}")

	qi = find("Quality Inspection")
	if not qi:
		template = frappe.db.get_value("Item", ITEM, "quality_inspection_template")
		params = frappe.get_all("Item Quality Inspection Parameter", filters={"parent": template}, fields=["specification", "min_value", "max_value"], order_by="idx")
		passing = {"Moisture (%)": 8.4, "Purity (%)": 99.6, "Admixture (%)": 0.4, "Total Ash (%)": 6.8, "Acid Insoluble Ash (%)": 0.9}
		doc = frappe.get_doc(
			{
				"doctype": "Quality Inspection", "inspection_type": "Incoming", "reference_type": "Purchase Receipt", "reference_name": pr,
				"item_code": ITEM, "batch_no": BATCH, "sample_size": 2, "inspected_by": "Administrator", "report_date": day("receipt"),
				"quality_inspection_template": template,
				"readings": [{"specification": p.specification, "numeric": 1, "min_value": p.min_value, "max_value": p.max_value, "reading_1": str(passing[p.specification])} for p in params],
			}
		).insert()
		doc.submit()
		qi = doc.name
	log("5", f"Quality Inspection {qi}: {frappe.db.get_value('Quality Inspection', qi, 'status')}")

	receipt = frappe.get_doc("Purchase Receipt", pr)
	if receipt.docstatus == 0:
		for row in receipt.items:
			row.quality_inspection = qi
		receipt.save()
		receipt.submit()

	pi = find("Purchase Invoice")
	if not pi:
		doc = make_purchase_invoice(pr)
		doc.update({"posting_date": day("invoice"), "set_posting_time": 1, "bill_no": "SAC/2026/0318", "bill_date": day("invoice")})
		doc.insert()
		doc.submit()
		pi = doc.name
	log("5", f"Purchase Invoice {pi}: INR {frappe.db.get_value('Purchase Invoice', pi, 'grand_total'):,.2f}")


# --- 6. Export Shipment -----------------------------------------------------------------------


def step_shipment():
	from exim.exim.doctype.export_shipment.export_shipment import make_export_shipment

	es = find("Export Shipment")
	if not es:
		doc = make_export_shipment(find("Sales Order"))
		doc.update(
			{
				"company": COMPANY, "port_of_loading": "Mundra", "port_of_discharge": "Singapore", "final_destination": "Singapore",
				"country_of_destination": "Singapore", "incoterm": "CIF", "loading_date": day("loading"), "etd": day("etd"), "eta": day("eta"),
				"shipping_line": "Bluewake Ocean Lines", "cha": "Kutchway Customs Brokers", "freight_forwarder": "Anchorvia Freight Forwarders",
				"transporter": "Halvadi Roadways", "no_of_containers": 1, "container_nos": "TRFU1000001",
			}
		)
		doc.set("containers", [{"container": "TRFU1000001", "container_type": "20ft Standard" if frappe.db.exists("Container Type", "20ft Standard") else None, "seal_no": "BWL-SEAL-77120", "item_code": ITEM, "net_weight": QTY * 1000}])
		doc.set(
			"charges",
			[
				{"charge_category": "Transport", "charge_type": "Transport to Port", "supplier": "Halvadi Roadways", "amount": 21000},
				{"charge_category": "CHA", "charge_type": "CHA Charges", "supplier": "Kutchway Customs Brokers", "amount": 45000, "remarks": "Includes lab test and fumigation"},
				{"charge_category": "Shipping Line", "charge_type": "Sea Freight", "supplier": "Bluewake Ocean Lines", "amount": 54000},
				{"charge_category": "Other", "charge_type": "Marine Insurance", "supplier": "Navrakshak Marine Insurance", "amount": 5400},
			],
		)
		doc.insert()
		es = doc.name
	log("6", f"Export Shipment {es}: charges INR {frappe.db.get_value('Export Shipment', es, 'total_expenses'):,.2f}")


# --- 7. Delivery Note and Sales Invoice -------------------------------------------------------------


def step_delivery_invoice():
	from exim.exim.doctype.export_shipment.export_shipment import make_delivery_note, make_sales_invoice

	es = find("Export Shipment")
	dn = find("Delivery Note")
	if not dn:
		doc = make_delivery_note(es)
		doc.update({"posting_date": day("dn_si"), "set_posting_time": 1})
		for row in doc.items:
			row.update({"use_serial_batch_fields": 1, "batch_no": BATCH, "warehouse": WAREHOUSE})
		doc.insert()
		doc.submit()
		dn = doc.name
	log("7", f"Delivery Note {dn}")

	si = find("Sales Invoice")
	if not si:
		doc = make_sales_invoice(es)
		doc.update(
			{
				"posting_date": day("dn_si"), "set_posting_time": 1, "incoterm": "CIF", "named_place": "Singapore",
				"freight_calculated": "By Qty", "freight": 600, "insurance": 60, "is_export_with_gst": 0, "port_code": "INMUN1",
				"vessel_no": "BLUEWAKE ARIES V.112", "conversion_rate": RATE,
			}
		)
		# the mapper copies the order's payment schedule, dated from the order; rebuild it from the
		# invoice date and the payment terms template
		doc.set("payment_schedule", [])
		doc.due_date = None
		doc.set_advances()
		for row in doc.advances:
			row.allocated_amount = min(flt(row.advance_amount), 11130)
		doc.insert()
		doc.submit()
		si = doc.name
	inv = frappe.db.get_value("Sales Invoice", si, ["total_fob_value", "total_meis", "grand_total"], as_dict=True)
	log("7", f"Sales Invoice {si}: USD {inv.grand_total:,.2f}, FOB INR {inv.total_fob_value:,.2f}, RoDTEP INR {inv.total_meis:,.2f}")


# --- 8. Shipped, arrived, delivered ---------------------------------------------------------------


def step_milestones():
	es = frappe.get_doc("Export Shipment", find("Export Shipment"))
	if not es.shipped_on:
		# first without shipping bill, BL and vessel: exim must refuse
		es.shipped_on = day("shipped")
		try:
			es.save()
			frappe.flags.tf01_shipped_guard = "not blocked"
		except frappe.ValidationError as e:
			frappe.flags.tf01_shipped_guard = frappe.utils.strip_html(str(e))
			frappe.clear_last_message()
		frappe.db.rollback()
		es = frappe.get_doc("Export Shipment", es.name)
		es.update(
			{
				"shipping_bill_no": "4815201", "shipping_bill_date": day("shipping_bill"), "bl_no": "BWOL-MUN-SIN-0091", "bl_date": day("bl"),
				"vessel_name": "BLUEWAKE ARIES V.112", "shipped_on": day("shipped"),
			}
		)
		es.save()
		# kept as a comment on the shipment, for the checks and for anyone reading the timeline
		es.add_comment("Comment", f"TF-01 check: setting Shipped On without shipping bill, BL and vessel gave: {frappe.flags.tf01_shipped_guard}")
	if not es.arrived_on:
		es.arrived_on = day("arrived")
		es.save()
	if not es.delivered_on:
		es.delivered_on = day("delivered")
		es.save()

	si = frappe.get_doc("Sales Invoice", find("Sales Invoice"))
	if not si.shipping_bill_number:
		si.shipping_bill_number, si.shipping_bill_date = "4815201", day("shipping_bill")
		si.save()  # allowed on a submitted invoice
	log("8", f"Export Shipment {es.name}: {es.status}, net value after charges INR {flt(es.net_value_after_charges):,.2f}")


# --- 9. Balance ---------------------------------------------------------------------------------


def step_balance():
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	pe = find("Payment Entry", reference_no="TF01-BAL")
	if not pe:
		doc = get_payment_entry("Sales Invoice", find("Sales Invoice"), party_amount=25970, bank_account=USD_BANK)
		doc.update({"posting_date": day("balance"), "reference_no": "TF01-BAL", "reference_date": day("balance"), "mode_of_payment": "Wire Transfer"})
		doc.insert()
		doc.submit()
		pe = doc.name
	log("9", f"Balance Payment Entry {pe}: USD 25,970")


# --- 10. BRC ------------------------------------------------------------------------------------


def step_brc():
	si = find("Sales Invoice")
	brc = frappe.get_doc("BRC Management", frappe.db.get_value("BRC Management", {"invoice_no": si}, "name"))
	if brc.docstatus == 0:
		if not brc.shipping_bill_details:
			brc.append("shipping_bill_details", {"shipping_bill": "4815201", "shipping_date": day("shipping_bill"), "shipping_bill_amount": frappe.db.get_value("Sales Invoice", si, "rounded_total") or frappe.db.get_value("Sales Invoice", si, "grand_total")})
		if not brc.brc_payment:
			for ref, amount, brc_no in (("TF01-ADV", 11130, "SBIN-BRC-260117"), ("TF01-BAL", 25970, "SBIN-BRC-260358")):
				brc.append("brc_payment", {"voucher_type": "Payment Entry", "voucher_no": find("Payment Entry", reference_no=ref), "brc_no": brc_no, "brc_date": day("brc"), "brc_amount": amount})
		brc.save()
		brc.submit()
	log("10", f"BRC Management {brc.name}: {frappe.db.get_value('BRC Management', brc.name, ['total_payment_receipt', 'status'])}")


# --- 11. RoDTEP claim, final costing, documents -------------------------------------------------


def step_close():
	from exim.exim.doctype.rodtep_claim.rodtep_claim import journal_entry_list

	si = find("Sales Invoice")
	claim = find("Rodtep Claim")
	if not claim:
		rows = [r for r in journal_entry_list(day("dn_si"), day("dn_si"), COMPANY) if r.cheque_no == si]
		doc = frappe.get_doc(
			{
				"doctype": "Rodtep Claim", "script_number": "RODTEP-TF01-0001", "company": COMPANY, "posting_date": day("rodtep"),
				"start_date": day("dn_si"), "end_date": day("dn_si"), "credit_account": "RoDTEP Scrip Ledger - TF",
				"rodtep_details": [{"je_no": r.je_no, "account": r.account, "debit_amount": r.debit_amount, "cheque_no": r.cheque_no, "cheque_date": r.cheque_date, "shipping_bill_no": r.shipping_bill_no} for r in rows],
			}
		).insert()
		doc.submit()
		claim = doc.name
	log("11", f"Rodtep Claim {claim}: INR {frappe.db.get_value('Rodtep Claim', claim, 'total_debit_amount'):,.2f}")

	es = frappe.get_doc("Export Shipment", find("Export Shipment"))
	changed = False
	for row in es.required_documents:
		if row.tracker_status != "Sent to Buyer":
			row.tracker_status = "Sent to Buyer"
			row.received_on = row.received_on or day("delivered")
			row.sent_on = row.sent_on or day("delivered")
			changed = True
	if es.status != "Final Costing":
		es.status = "Final Costing"  # exim's "Mark Final Costing" step, allowed once Delivered On is set
		changed = True
	if changed:
		es.save()
	log("11", f"Export Shipment {es.name}: {es.status}, documents {es.document_status}")


STEPS = [
	step_lead_opportunity_rfq,
	step_supplier_quotations,
	step_costing_quotation_order,
	step_advance,
	step_purchase,
	step_shipment,
	step_delivery_invoice,
	step_milestones,
	step_balance,
	step_brc,
	step_close,
]


def rebuild_invoice_chain():
	"""Cancel and remove TF-01's invoice and everything after it (RoDTEP claim, BRC, balance
	payment, exim's Journal Entries), then run the order again so they are recreated. Used once,
	after the 1.5% drawback default was replaced by the Item's rate (step 6)."""
	si = find("Sales Invoice")
	if not si:
		print("no TF-01 invoice")
		return
	chain = []
	claim = find("Rodtep Claim")
	if claim:
		chain.append(("Rodtep Claim", claim))
		jv = frappe.db.get_value("Rodtep Claim", claim, "journal_entry_ref")
		if jv:
			chain.append(("Journal Entry", jv))
	brc = frappe.db.get_value("BRC Management", {"invoice_no": si}, "name")
	if brc:
		chain.append(("BRC Management", brc))
	bal = find("Payment Entry", reference_no="TF01-BAL")
	if bal:
		chain.append(("Payment Entry", bal))
	chain.append(("Sales Invoice", si))
	chain += [("Journal Entry", jv) for jv in frappe.get_all("Journal Entry", filters={"cheque_no": si, "demo_ref": REF}, pluck="name")]

	for doctype, name in chain:
		doc = frappe.get_doc(doctype, name)
		if doc.docstatus == 1:
			doc.cancel()
			print(f"cancelled {doctype} {name}")
	for doctype, name in chain:
		if frappe.db.exists(doctype, name):
			frappe.delete_doc(doctype, name, force=True)
			print(f"deleted   {doctype} {name}")
	frappe.db.commit()
	run()

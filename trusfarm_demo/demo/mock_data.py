"""Mock data for the TrusFarm demo (step 6): orders TF-01 to TF-10, the sales pipeline (TF-11 to
TF-14) and five open leads.

Commands (see trusfarm_demo/commands.py):
  bench --site trusfarm.local demo-data create   builds everything; safe to run twice
  bench --site trusfarm.local demo-data reset    shows the counts, asks, then removes only
                                                 records with a Demo Ref; masters stay
  bench --site trusfarm.local demo-data check    checks the result against the database

Dates are days from today (minus = past). Every record goes through normal Frappe documents and
the apps' own mapping functions and is tagged with its Demo Ref. Each step looks for its own
record first, so a second run only fills what is missing. TF-01 is built by demo/tf01.py.
All buyers, suppliers and numbers are fictional.
"""

import frappe
from frappe.utils import add_days, flt, today

COMPANY = "TrusFarm"
RATE = 90
WAREHOUSE = "Halvad Warehouse - TF"
USD_BANK = "EEFC USD Account - TF"
LEADS_REF = "TF-LEADS"

# buyer (renamed from the "... Demo ..." names): discharge port, country
BUYERS = {
	"Lionbay Spice Trading Pte Ltd": ("Singapore", "Singapore"),
	"Dunecrest Foodstuff Trading LLC": ("Jebel Ali", "United Arab Emirates"),
	"Mekora Nut Processing Co Ltd": ("Ho Chi Minh City", "Vietnam"),
	"Havenkruid Spice Import BV": ("Rotterdam", "Netherlands"),
	"Bosforia Food Import AS": ("Istanbul", "Türkiye"),
	"Garden Harbor Foods Inc": ("New York", "United States"),
}

# ref: buyer, item, MT, USD/MT, cost INR/MT, supplier, load port, container
ORDERS = {
	"TF-02": ("Dunecrest Foodstuff Trading LLC", "Coriander Seeds - Eagle (Whole and Split)", 24, 1250, 92000, "Kesarvan Agri Traders", "Kandla", "TRFU1000002"),
	"TF-03": ("Mekora Nut Processing Co Ltd", "Peanuts - Bold", 19, 1240, 97000, "Girnarva Peanut Mills", "Mundra", "TRFU1000003"),
	"TF-04": ("Havenkruid Spice Import BV", "Fennel Seeds - Europe Quality", 13, 1750, 118000, "Gondalika Agro Traders", "Mundra", "TRFU1000004"),
	"TF-05": ("Bosforia Food Import AS", "Sesame Seeds - Natural", 19, 1560, 114000, "Tilvara Oilseeds", "Mundra", "TRFU1000005"),
	"TF-06": ("Garden Harbor Foods Inc", "Guar Gum - 99.50% Purity", 18, 1780, 122000, "Banasvi Guar Industries", "Mundra", "TRFU1000006"),
	"TF-07": ("Dunecrest Foodstuff Trading LLC", "Fennel Seeds - Gulf Quality", 13, 1620, 115000, "Saurvali Agri Commodities", "Kandla", "TRFU1000007"),
	"TF-08": ("Lionbay Spice Trading Pte Ltd", "Cumin Seeds - Singapore Quality", 14, 2680, 207000, "Saurvali Agri Commodities", "Mundra", "TRFU1000008"),
	"TF-09": ("Havenkruid Spice Import BV", "Sesame Seeds - Hulled", 19, 1950, 143000, "Tilvara Oilseeds", "Mundra", None),
	"TF-10": ("Mekora Nut Processing Co Ltd", "Peanuts - Java", 19, 1300, 100000, "Girnarva Peanut Mills", "Mundra", None),
}

# shipment charges: transport INR, CHA INR, freight USD, insurance USD
CHARGES = {
	"TF-02": (36000, 50000, 650, 50),
	"TF-03": (29000, 52000, 800, 50),
	"TF-04": (20000, 58000, 2100, 70),
	"TF-05": (28500, 48000, 1400, 70),
	"TF-06": (30000, 55000, 3200, 90),
	"TF-07": (20000, 48000, 650, 50),
	"TF-08": (21000, 45000, 600, 60),
}

# Day offsets per order. s = supplier invoice; quote/so/adv/po/pr follow from it.
# loading, invoice (DN and SI), shipping bill, shipped, arrived, delivered, etd, eta, balance due,
# balance paid. None = not yet. TF-09 and TF-10 stop before the purchase is received.
STAGES = {
	"TF-02": dict(s=-80, loading=-64, invoice=-63, sb=-62, shipped=-60, arrived=-50, delivered=-45, etd=-60, eta=-50, due=None, paid=-15),
	"TF-03": dict(s=-70, loading=-54, invoice=-53, sb=-52, shipped=-50, arrived=-35, delivered=None, etd=-50, eta=-35, due=-10, paid=None),
	"TF-04": dict(s=-40, loading=-24, invoice=-23, sb=-22, shipped=-20, arrived=None, delivered=None, etd=-20, eta=12, due=10, paid=None),
	"TF-05": dict(s=-25, loading=-12, invoice=-11, sb=-10, shipped=-8, arrived=None, delivered=None, etd=-8, eta=14, due=20, paid=None),
	"TF-06": dict(s=-15, loading=-1, invoice=-1, sb=None, shipped=None, arrived=None, delivered=None, etd=3, eta=28, due=40, paid=None),
	# TF-07 loads in 5 days, but exim moves a shipment to Loading as soon as a loading date is
	# entered, so it stays without one to remain in Planning
	"TF-07": dict(s=-80, planned_loading=5, loading=None, invoice=None, sb=None, shipped=None, arrived=None, delivered=None, etd=8, eta=18, due=None, paid=None),
	"TF-08": dict(s=-5, loading=-1, invoice=-1, sb=None, shipped=None, arrived=None, delivered=None, etd=3, eta=12, due=40, paid=None),
	"TF-09": dict(so=-20, adv=-18, po=-15),
	"TF-10": dict(so=-12, advance_due=-5),
}

# document tracker targets
RECEIVED_EARLY = ["Proforma Invoice", "Lab Test Report", "Aflatoxin Certificate", "Commercial Invoice", "Packing List", "Shipping Instructions", "VGM Declaration"]
DOCUMENTS = {
	"TF-02": "all_sent", "TF-03": "all_sent", "TF-05": "all_sent",
	# all received except these two, hand-set due dates -5 and -3: the only late documents
	"TF-04": {"received": "all_but", "pending": {"Final BL": -5, "Certificate of Origin": -3}},
	"TF-06": {"received": RECEIVED_EARLY},
	"TF-07": {"received": ["Proforma Invoice", "Lab Test Report"]},
	"TF-08": {"received": RECEIVED_EARLY, "draft": ["Draft BL"]},
}
# small "SAMPLE DOCUMENT" PDFs on received documents
ATTACHMENTS = {
	"TF-08": ["Proforma Invoice", "Lab Test Report", "Commercial Invoice", "Packing List"],
	"TF-02": ["Phytosanitary Certificate", "Fumigation Certificate", "Certificate of Origin"],
}

LEADS = [
	("Ingrid", "Holm", "Fjordmill Feeds AB", "Sweden", "Animal Feed", "ingrid.holm@example.com"),
	("Camila", "Rojas", "Andevia Pharma SA", "Chile", "Pharmaceuticals", "camila.rojas@example.com"),
	("Pieter", "Botha", "Karoo Pressworks Pty Ltd", "South Africa", "Oil Extraction", "pieter.botha@example.com"),
	("Claire", "Dubois", "Lumeria Botanics Inc", "Canada", "Cosmetics", "claire.dubois@example.com"),
	("Omar", "Farouk", "Deltagrain Foods SAE", "Egypt", "Food, Beverage & Tobacco", "omar.farouk@example.com"),
]


def day(offset):
	return add_days(today(), offset)


def find(ref, doctype, **filters):
	return frappe.db.get_value(doctype, {"demo_ref": ref, **filters}, "name")


def tagged(ref):
	"""Set the Demo Ref for everything inserted inside the block (trusfarm_demo.demo_ref.tag)."""

	class _Tag:
		def __enter__(self):
			frappe.flags.demo_ref = ref

		def __exit__(self, *args):
			frappe.flags.demo_ref = None

	return _Tag()


def log(ref, text):
	print(f"{ref:<8} {text}")


# --- order building blocks (the same steps as TF-01) ---------------------------------------------


def quotation_and_order(ref, buyer, item, qty, usd, so_day, load_port):
	from erpnext.selling.doctype.quotation.quotation import make_sales_order

	port, country = BUYERS[buyer]
	q = find(ref, "Quotation")
	if not q:
		doc = frappe.get_doc(
			{
				"doctype": "Quotation", "quotation_to": "Customer", "party_name": buyer, "company": COMPANY,
				"transaction_date": day(so_day - 3), "currency": "USD", "conversion_rate": RATE, "order_type": "Sales",
				"incoterm": "CIF", "named_place": port, "port_of_loading": load_port, "port_of_discharge": port,
				"final_destination": port, "country_of_destination": country, "payment_terms_template": "30% Advance, 70% Against BL",
				"items": [{"item_code": item, "qty": qty, "uom": "MT", "rate": usd}],
			}
		).insert()
		doc.submit()
		q = doc.name
	so = find(ref, "Sales Order")
	if not so:
		doc = make_sales_order(q)
		doc.update({"transaction_date": day(so_day), "delivery_date": day(so_day + 30), "po_no": f"{ref}/PO", "po_date": day(so_day)})
		for row in doc.items:
			row.delivery_date = day(so_day + 30)
		doc.insert()
		so = doc.name
	return q, so


def submit_order(so, advance_due=None):
	doc = frappe.get_doc("Sales Order", so)
	if doc.docstatus:
		return
	if advance_due is not None:
		doc.payment_schedule[0].due_date = day(advance_due)
		doc.save()
	doc.submit()


def advance(ref, so, adv_day):
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	pe = find(ref, "Payment Entry", reference_no=f"{ref}-ADV")
	if not pe:
		total = flt(frappe.db.get_value("Sales Order", so, "grand_total"))
		doc = get_payment_entry("Sales Order", so, party_amount=flt(total * 0.3, 2), bank_account=USD_BANK)
		doc.update({"posting_date": day(adv_day), "reference_no": f"{ref}-ADV", "reference_date": day(adv_day), "mode_of_payment": "Wire Transfer"})
		doc.insert()
		doc.submit()
		pe = doc.name
	return pe


def purchase_order(ref, so, supplier, item, qty, cost, po_day, receive_day):
	from erpnext.controllers.accounts_controller import get_taxes_and_charges

	po = find(ref, "Purchase Order")
	if not po:
		# the line carries its Sales Order line, as ERPNext's "Purchase Order from Sales Order" does
		so_item = frappe.db.get_value("Sales Order Item", {"parent": so, "item_code": item}, "name")
		doc = frappe.get_doc(
			{
				"doctype": "Purchase Order", "company": COMPANY, "supplier": supplier, "transaction_date": day(po_day),
				"schedule_date": day(receive_day), "set_warehouse": WAREHOUSE, "taxes_and_charges": "Input GST In-state - TF",
				"items": [{"item_code": item, "qty": qty, "uom": "MT", "rate": cost, "schedule_date": day(receive_day), "warehouse": WAREHOUSE, "sales_order": so, "sales_order_item": so_item}],
			}
		)
		doc.set("taxes", get_taxes_and_charges("Purchase Taxes and Charges Template", "Input GST In-state - TF"))
		doc.insert()
		doc.submit()
		po = doc.name
	return po


def receive_and_bill(ref, po, item, pr_day, pi_day, supplier):
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
	from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

	batch = f"{ref.replace('-', '')}-B01"
	if not frappe.db.exists("Batch", batch):
		frappe.get_doc({"doctype": "Batch", "batch_id": batch, "item": item, "manufacturing_date": day(pr_day - 2), "expiry_date": day(pr_day - 2 + (363 if "Peanut" in item else 728))}).insert()
	pr = find(ref, "Purchase Receipt")
	if not pr:
		doc = make_purchase_receipt(po)
		doc.update({"posting_date": day(pr_day), "set_posting_time": 1, "supplier_delivery_note": f"{ref}/DC"})
		for row in doc.items:
			row.update({"use_serial_batch_fields": 1, "batch_no": batch, "warehouse": WAREHOUSE})
		doc.insert()
		pr = doc.name
	qi = find(ref, "Quality Inspection")
	if not qi:
		template = frappe.db.get_value("Item", item, "quality_inspection_template")
		params = frappe.get_all("Item Quality Inspection Parameter", filters={"parent": template}, fields=["specification", "min_value", "max_value"], order_by="idx")
		doc = frappe.get_doc(
			{
				"doctype": "Quality Inspection", "inspection_type": "Incoming", "reference_type": "Purchase Receipt", "reference_name": pr,
				"item_code": item, "batch_no": batch, "sample_size": 2, "inspected_by": "Administrator", "report_date": day(pr_day),
				"quality_inspection_template": template,
				# midway between the limits: a passing reading
				"readings": [{"specification": p.specification, "numeric": 1, "min_value": p.min_value, "max_value": p.max_value, "reading_1": str(round((flt(p.min_value) + flt(p.max_value)) / 2, 3))} for p in params],
			}
		).insert()
		doc.submit()
		qi = doc.name
	receipt = frappe.get_doc("Purchase Receipt", pr)
	if receipt.docstatus == 0:
		for row in receipt.items:
			row.quality_inspection = qi
		receipt.save()
		receipt.submit()
	pi = find(ref, "Purchase Invoice")
	if not pi:
		doc = make_purchase_invoice(pr)
		doc.update({"posting_date": day(pi_day), "set_posting_time": 1, "bill_no": f"{supplier[:3].upper()}/{ref}", "bill_date": day(pi_day)})
		doc.insert()
		doc.submit()
		pi = doc.name
	return batch, pr, qi, pi


def shipment(ref, so, buyer, item, qty, load_port, container, st):
	from exim.exim.doctype.export_shipment.export_shipment import make_export_shipment

	es = find(ref, "Export Shipment")
	if es:
		return es
	port, country = BUYERS[buyer]
	transport, cha, freight, insurance = CHARGES[ref]
	doc = make_export_shipment(so)
	doc.update(
		{
			"company": COMPANY, "port_of_loading": load_port, "port_of_discharge": port, "final_destination": port,
			"country_of_destination": country, "incoterm": "CIF", "loading_date": day(st["loading"]) if st["loading"] is not None else None,
			"etd": day(st["etd"]), "eta": day(st["eta"]), "shipping_line": "Bluewake Ocean Lines", "cha": "Kutchway Customs Brokers",
			"freight_forwarder": "Anchorvia Freight Forwarders", "transporter": "Halvadi Roadways", "no_of_containers": 1, "container_nos": container,
			"remarks": f"Planned loading: {day(st['planned_loading'])}" if st.get("planned_loading") is not None else None,
		}
	)
	doc.set("containers", [{"container": container, "seal_no": f"BWL-SEAL-{container[-4:]}", "item_code": item, "net_weight": qty * 1000}])
	doc.set(
		"charges",
		[
			{"charge_category": "Transport", "charge_type": "Transport to Port", "supplier": "Halvadi Roadways", "amount": transport},
			{"charge_category": "CHA", "charge_type": "CHA Charges", "supplier": "Kutchway Customs Brokers", "amount": cha, "remarks": "Includes lab test and fumigation"},
			{"charge_category": "Shipping Line", "charge_type": "Sea Freight", "supplier": "Bluewake Ocean Lines", "amount": flt(freight * RATE)},
			{"charge_category": "Other", "charge_type": "Marine Insurance", "supplier": "Navrakshak Marine Insurance", "amount": flt(insurance * RATE)},
		],
	)
	doc.insert()
	return doc.name


def deliver_and_invoice(ref, es, batch, st):
	from exim.exim.doctype.export_shipment.export_shipment import make_delivery_note, make_sales_invoice

	transport, cha, freight, insurance = CHARGES[ref]
	dn = find(ref, "Delivery Note")
	if not dn:
		doc = make_delivery_note(es)
		doc.update({"posting_date": day(st["invoice"]), "set_posting_time": 1})
		for row in doc.items:
			row.update({"use_serial_batch_fields": 1, "batch_no": batch, "warehouse": WAREHOUSE})
		doc.insert()
		doc.submit()
		dn = doc.name
	si = find(ref, "Sales Invoice")
	if not si:
		doc = make_sales_invoice(es)
		doc.update(
			{
				"posting_date": day(st["invoice"]), "set_posting_time": 1, "incoterm": "CIF", "freight_calculated": "By Qty",
				"freight": freight, "insurance": insurance, "is_export_with_gst": 0, "port_code": "INIXY1" if ref in ("TF-02", "TF-07") else "INMUN1",
				"conversion_rate": RATE,
			}
		)
		doc.set("payment_schedule", [])  # rebuilt from the invoice date, not the order's
		doc.due_date = None
		doc.set_advances()
		doc.insert()
		if st.get("due") is not None:
			# The plan gives each balance its own due date. ERPNext refuses a due date later than the
			# template allows (party.py validate_due_date_with_template: "70% Against BL" = invoice
			# date + 7 days), so this invoice keeps the two schedule lines but not the template link.
			doc.payment_terms_template = None
			doc.payment_schedule[-1].due_date = day(st["due"])
			doc.due_date = day(st["due"])
			doc.save()
		doc.submit()
		si = doc.name
	return dn, si


def milestones(ref, es_name, si, st):
	es = frappe.get_doc("Export Shipment", es_name)
	if st["shipped"] is not None and not es.shipped_on:
		es.update(
			{
				"shipping_bill_no": f"48{ref[-2:]}201", "shipping_bill_date": day(st["sb"]), "bl_no": f"BWOL-{ref}", "bl_date": day(st["shipped"]),
				"vessel_name": "BLUEWAKE ARIES V.1" + ref[-2:], "shipped_on": day(st["shipped"]),
			}
		)
		es.save()
	if st.get("arrived") is not None and not es.arrived_on:
		es.arrived_on = day(st["arrived"])
		es.save()
	if st.get("delivered") is not None and not es.delivered_on:
		es.delivered_on = day(st["delivered"])
		es.save()
	if si and st["shipped"] is not None:
		inv = frappe.get_doc("Sales Invoice", si)
		if not inv.shipping_bill_number:
			inv.shipping_bill_number, inv.shipping_bill_date = es.shipping_bill_no, es.shipping_bill_date
			inv.save()


def balance(ref, si, paid_day):
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	pe = find(ref, "Payment Entry", reference_no=f"{ref}-BAL")
	if not pe:
		doc = get_payment_entry("Sales Invoice", si, bank_account=USD_BANK)
		doc.update({"posting_date": day(paid_day), "reference_no": f"{ref}-BAL", "reference_date": day(paid_day), "mode_of_payment": "Wire Transfer"})
		doc.insert()
		doc.submit()
		pe = doc.name
	return pe


def documents(ref, es_name, st):
	target = DOCUMENTS.get(ref)
	if not target:
		return
	es = frappe.get_doc("Export Shipment", es_name)
	when = day(st.get("shipped") if st.get("shipped") is not None else -1)
	changed = False

	def set_row(row, status):
		nonlocal changed
		if row.tracker_status != status:
			row.tracker_status = status
			row.received_on = row.received_on or when
			if status == "Sent to Buyer":
				row.sent_on = row.sent_on or when
			changed = True

	for row in es.required_documents:
		if target == "all_sent":
			if row.is_mandatory:
				set_row(row, "Sent to Buyer")
		elif target.get("received") == "all_but":
			if row.document_type in target["pending"]:
				due = day(target["pending"][row.document_type])
				if str(row.due_date) != str(due):
					row.due_date = due  # hand-set: the tracker keeps it
					changed = True
			elif row.is_mandatory:
				set_row(row, "Final Received")
		else:
			if row.document_type in target.get("received", []):
				set_row(row, "Final Received")
			elif row.document_type in target.get("draft", []):
				set_row(row, "Draft Received")
	if changed:
		es.save()
	attach_samples(ref, es.name)


def attach_samples(ref, es_name):
	from trusfarm_demo.demo.sample_pdf import demo_pdf

	wanted = ATTACHMENTS.get(ref)
	if not wanted:
		return
	es = frappe.get_doc("Export Shipment", es_name)
	changed = False
	for row in es.required_documents:
		if row.document_type in wanted and not row.attachment:
			name = f"{ref}-{row.document_type.replace(' ', '-').replace('/', '')}-SAMPLE.pdf"
			f = frappe.get_doc(
				{
					"doctype": "File", "file_name": name, "is_private": 1, "attached_to_doctype": "Export Shipment",
					"attached_to_name": es.name, "content": demo_pdf(row.document_type, ref, es.customer_name),
				}
			).insert(ignore_permissions=True)
			row.attachment = f.file_url
			changed = True
	if changed:
		es.save()


def build_order(ref):
	buyer, item, qty, usd, cost, supplier, load_port, container = ORDERS[ref]
	st = STAGES[ref]
	with tagged(ref):
		if ref == "TF-09":
			q, so = quotation_and_order(ref, buyer, item, qty, usd, st["so"], load_port)
			submit_order(so)
			advance(ref, so, st["adv"])
			po = purchase_order(ref, so, supplier, item, qty, cost, st["po"], st["po"] + 25)
			log(ref, f"{so} with advance, {po} placed, goods not received")
			return
		if ref == "TF-10":
			q, so = quotation_and_order(ref, buyer, item, qty, usd, st["so"], load_port)
			submit_order(so, advance_due=st["advance_due"])
			log(ref, f"{so}, advance due {day(st['advance_due'])}, not received")
			return
		s = st["s"]
		q, so = quotation_and_order(ref, buyer, item, qty, usd, s - 17, load_port)
		submit_order(so)
		advance(ref, so, s - 15)
		po = purchase_order(ref, so, supplier, item, qty, cost, s - 13, s - 1)
		batch, pr, qi, pi = receive_and_bill(ref, po, item, s - 1, s, supplier)
		es = shipment(ref, so, buyer, item, qty, load_port, container, st)
		dn = si = None
		if st["invoice"] is not None:
			dn, si = deliver_and_invoice(ref, es, batch, st)
		milestones(ref, es, si, st)
		if st.get("paid") is not None:
			balance(ref, si, st["paid"])
		documents(ref, es, st)
		status = frappe.db.get_value("Export Shipment", es, ["status", "net_value_after_charges"])
		log(ref, f"{so} / {pi} / {es} {status[0]}, net value INR {flt(status[1]):,.2f}" + (f" / {si}" if si else ""))


# --- pipeline and leads -------------------------------------------------------------------------


def pipeline():
	from erpnext.buying.doctype.request_for_quotation.request_for_quotation import make_supplier_quotation_from_rfq

	from trusfarm_demo.demo.tf01 import QUOTES

	# TF-11: quotation sent, waiting
	with tagged("TF-11"):
		if not find("TF-11", "Quotation"):
			frappe.get_doc(
				{
					"doctype": "Quotation", "quotation_to": "Customer", "party_name": "Garden Harbor Foods Inc", "company": COMPANY,
					"transaction_date": day(-6), "valid_till": day(24), "currency": "USD", "conversion_rate": RATE, "incoterm": "CIF", "named_place": "New York",
					"port_of_loading": "Mundra", "port_of_discharge": "New York", "payment_terms_template": "30% Advance, 70% Against BL",
					"items": [{"item_code": "Fennel Seeds - USA Quality", "qty": 15, "uom": "MT", "rate": 1690}],
				}
			).insert().submit()
		log("TF-11", f"Quotation {find('TF-11', 'Quotation')} waiting")

	# TF-12: the live-demo inquiry, like TF-01 up to the supplier quotations
	with tagged("TF-12"):
		opp = find("TF-12", "Opportunity")
		if not opp:
			opp = frappe.get_doc(
				{
					"doctype": "Opportunity", "opportunity_from": "Customer", "party_name": "Lionbay Spice Trading Pte Ltd", "company": COMPANY,
					"transaction_date": day(-3), "currency": "USD", "conversion_rate": RATE,
					"items": [{"item_code": "Cumin Seeds - Singapore Quality", "qty": 14, "uom": "MT", "rate": 2650}],
				}
			).insert().name
		rfq = find("TF-12", "Request for Quotation")
		if not rfq:
			doc = frappe.get_doc(
				{
					"doctype": "Request for Quotation", "company": COMPANY, "transaction_date": day(-3), "schedule_date": day(20), "opportunity": opp,
					"message_for_supplier": "Please quote your best rate per MT for 14 MT, packed in 25 kg PP bags.",
					"suppliers": [{"supplier": s, "send_email": 0} for s in QUOTES],
					"items": [{"item_code": "Cumin Seeds - Singapore Quality", "qty": 14, "uom": "MT", "conversion_factor": 1, "schedule_date": day(20), "warehouse": WAREHOUSE}],
				}
			).insert()
			doc.submit()
			rfq = doc.name
		for supplier, (rate, transport) in QUOTES.items():
			if not find("TF-12", "Supplier Quotation", supplier=supplier):
				sq = make_supplier_quotation_from_rfq(rfq, for_supplier=supplier)
				sq.transaction_date, sq.valid_till, sq.port = day(-2), day(20), None
				for row in sq.items:
					row.rate = rate
				if transport:
					sq.append("port_charges", {"charge_type": "Transport to Port", "amount": transport, "remarks": "Transport to Mundra"})
				sq.insert()
				sq.submit()
		log("TF-12", f"Opportunity {opp}, RFQ {rfq}, 3 supplier quotations, no costing or quotation")

	# TF-13: quotation lost on price
	with tagged("TF-13"):
		if not frappe.db.exists("Quotation Lost Reason", "Price too high"):
			frappe.get_doc({"doctype": "Quotation Lost Reason", "order_lost_reason": "Price too high"}).insert()
		q = find("TF-13", "Quotation")
		if not q:
			doc = frappe.get_doc(
				{
					"doctype": "Quotation", "quotation_to": "Customer", "party_name": "Bosforia Food Import AS", "company": COMPANY,
					"transaction_date": day(-40), "currency": "USD", "conversion_rate": RATE, "incoterm": "CIF", "named_place": "Istanbul",
					"port_of_loading": "Mundra", "port_of_discharge": "Istanbul", "payment_terms_template": "30% Advance, 70% Against BL",
					"items": [{"item_code": "Sesame Seeds - Natural", "qty": 19, "uom": "MT", "rate": 1620}],
				}
			).insert()
			doc.submit()
			q = doc.name
		doc = frappe.get_doc("Quotation", q)
		if doc.status != "Lost":
			doc.declare_enquiry_lost([{"lost_reason": "Price too high"}], [], "Buyer found a cheaper offer.")
		log("TF-13", f"Quotation {q} {frappe.db.get_value('Quotation', q, 'status')}")

	# TF-14: RFQ to 3 suppliers, 2 replied
	with tagged("TF-14"):
		rfq = find("TF-14", "Request for Quotation")
		suppliers = ["Kesarvan Agri Traders", "Saurvali Agri Commodities", "Gondalika Agro Traders"]
		if not rfq:
			doc = frappe.get_doc(
				{
					"doctype": "Request for Quotation", "company": COMPANY, "transaction_date": day(-4), "schedule_date": day(25),
					"message_for_supplier": "Please quote your best rate per MT for 14 MT.",
					"suppliers": [{"supplier": s, "send_email": 0} for s in suppliers],
					"items": [{"item_code": "Cumin Seeds - Gulf Quality", "qty": 14, "uom": "MT", "conversion_factor": 1, "schedule_date": day(25), "warehouse": WAREHOUSE}],
				}
			).insert()
			doc.submit()
			rfq = doc.name
		for supplier, rate in zip(suppliers[:2], (203500, 201000)):
			if not find("TF-14", "Supplier Quotation", supplier=supplier):
				sq = make_supplier_quotation_from_rfq(rfq, for_supplier=supplier)
				sq.transaction_date, sq.valid_till = day(-2), day(15)
				for row in sq.items:
					row.rate = rate
				sq.insert()
				sq.submit()
		log("TF-14", f"RFQ {rfq}: 2 of 3 suppliers replied")


def leads():
	for name in ("Animal Feed", "Oil Extraction"):
		if not frappe.db.exists("Industry Type", name):
			frappe.get_doc({"doctype": "Industry Type", "industry": name}).insert()
	with tagged(LEADS_REF):
		for first, last, org, country, industry, email in LEADS:
			if not frappe.db.exists("Lead", {"email_id": email}):
				frappe.get_doc(
					{"doctype": "Lead", "first_name": first, "last_name": last, "company_name": org, "country": country, "industry": industry, "email_id": email, "status": "Open", "company": COMPANY}
				).insert()
	log(LEADS_REF, f"{frappe.db.count('Lead', {'demo_ref': LEADS_REF})} open leads")


# --- commands --------------------------------------------------------------------------------------


def create():
	frappe.flags.mute_emails = True
	from trusfarm_demo.demo import tf01
	from trusfarm_demo.setup import sample_shipments

	# the step 3 sample shipments carry no Demo Ref and are replaced by the orders below
	sample_shipments.remove()
	tf01.run()  # keeps TF-01 if it exists, completes it if not
	frappe.db.commit()
	for ref in ORDERS:
		build_order(ref)
		frappe.db.commit()
	from trusfarm_demo.demo import loading_sheets

	loading_sheets.run()  # Container Loading Sheets for TF-01 to TF-08
	pipeline()
	leads()
	frappe.db.commit()
	from trusfarm_demo.demo import leads as lead_data

	lead_data.run()  # fills the lead forms: details, 10 more leads, notes, follow-ups, events
	print("\nMock data done. Now run: bench --site trusfarm.local demo-data check")


def demo_records():
	"""(doctype, name, creation, docstatus, demo_ref) of every record with a Demo Ref, newest first."""
	from trusfarm_demo.demo_ref import DEMO_REF_DOCTYPES

	out = []
	for doctype in DEMO_REF_DOCTYPES:
		if not frappe.get_meta(doctype).has_field("demo_ref"):
			continue
		for r in frappe.get_all(doctype, filters={"demo_ref": ["is", "set"]}, fields=["name", "creation", "docstatus", "demo_ref"]):
			out.append((doctype, r.name, r.creation, r.docstatus, r.demo_ref))
	return sorted(out, key=lambda r: r[2], reverse=True)


def reset_counts():
	from collections import Counter

	records = demo_records()
	by_doctype = Counter(r[0] for r in records)
	by_ref = Counter(r[4] for r in records)
	return records, by_doctype, by_ref


def reset(confirmed=False):
	"""Cancel and delete every record with a Demo Ref, newest first. Masters stay."""
	records, by_doctype, by_ref = reset_counts()
	if not confirmed:
		return records
	# ERPNext removes a deleted transaction's (cancelled) ledger rows only when this setting is on
	# (erpnext/controllers/accounts_controller.py on_trash); switch it on for the reset only
	before = frappe.db.get_single_value("Accounts Settings", "delete_linked_ledger_entries")
	frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", 1)
	frappe.db.commit()
	try:
		_reset(records)
	finally:
		frappe.db.set_single_value("Accounts Settings", "delete_linked_ledger_entries", before or 0)
		frappe.db.commit()
	remove_orphan_ledger_rows()
	settle_link_cleanup()
	return records


def settle_link_cleanup():
	"""Frappe deletes a deleted document's comments and other dynamic links later, in a background
	job (frappe/model/delete_doc.py, delete_dynamic_links). `create` re-uses the same names (ES-0004
	...), so a late job would wipe the new document's comments. Run those jobs now and drop them."""
	from frappe.model.delete_doc import delete_dynamic_links
	from frappe.utils.background_jobs import get_queues

	method = "frappe.model.delete_doc.delete_dynamic_links"
	done = 0
	for queue in get_queues():
		for job in queue.get_jobs():
			kw = job.kwargs or {}
			if kw.get("site") == frappe.local.site and str(kw.get("method")) == method:
				delete_dynamic_links(**kw.get("kwargs", {}))
				job.delete()
				done += 1
	frappe.db.commit()
	return done


def remove_orphan_ledger_rows():
	"""Cancelled ledger rows whose document no longer exists (left by a reset that ran without the
	setting above). Only cancelled rows of missing vouchers are touched; live rows never are."""
	removed = 0
	for table, flag in (("GL Entry", "is_cancelled"), ("Stock Ledger Entry", "is_cancelled"), ("Payment Ledger Entry", "delinked")):
		rows = frappe.db.sql(f"select distinct voucher_type, voucher_no from `tab{table}` where {flag}=1", as_dict=True)
		for r in rows:
			if not frappe.db.exists(r.voucher_type, r.voucher_no):
				removed += frappe.db.count(table, {"voucher_type": r.voucher_type, "voucher_no": r.voucher_no, flag: 1})
				frappe.db.delete(table, {"voucher_type": r.voucher_type, "voucher_no": r.voucher_no, flag: 1})
	frappe.db.commit()
	return removed


def _reset(records):
	names = {(d, n) for d, n, *_ in records}
	# cancel newest first; a document that still has a live child is retried on the next pass
	for _ in range(4):
		pending = [(d, n) for d, n, c, s, r in records if frappe.db.get_value(d, n, "docstatus") == 1]
		if not pending:
			break
		for doctype, name in pending:
			try:
				frappe.get_doc(doctype, name).cancel()
				frappe.db.commit()
			except Exception:
				frappe.db.rollback()
	# leads that a customer points at: clear the link, keep the customer
	for lead in [n for d, n in names if d == "Lead"]:
		for customer in frappe.get_all("Customer", filters={"lead_name": lead}, pluck="name"):
			c = frappe.get_doc("Customer", customer)
			c.lead_name = None
			c.save()
	# ERPNext makes a Contact for each new lead (CRM Settings: auto creation of contact); remove the
	# ones that link only to demo leads, after the leads are gone
	demo_leads = {n for d, n in names if d == "Lead"}
	lead_contacts = set()
	for contact in frappe.get_all("Dynamic Link", filters={"parenttype": "Contact", "link_doctype": "Lead", "link_name": ["in", list(demo_leads) or [""]]}, pluck="parent"):
		links = frappe.get_all("Dynamic Link", filters={"parenttype": "Contact", "parent": contact}, fields=["link_doctype", "link_name"])
		if all(l.link_doctype == "Lead" and l.link_name in demo_leads for l in links):
			lead_contacts.add(contact)
	vouchers = [n for d, n in names]
	for doctype, name, *_ in records:
		if frappe.db.exists(doctype, name):
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
	for contact in lead_contacts:
		if frappe.db.exists("Contact", contact):
			frappe.delete_doc("Contact", contact, force=True, ignore_permissions=True)
	# records the deleted documents left behind without a Demo Ref of their own
	if vouchers:
		for dt, field in (("Serial and Batch Bundle", "voucher_no"), ("Repost Item Valuation", "voucher_no"), ("Repost Payment Ledger Items", "voucher_no")):
			if frappe.db.exists("DocType", dt) and frappe.get_meta(dt).has_field(field):
				for name in frappe.get_all(dt, filters={field: ["in", vouchers]}, pluck="name"):
					doc = frappe.get_doc(dt, name)
					if doc.docstatus == 1:
						doc.cancel()
					frappe.delete_doc(dt, name, force=True, ignore_permissions=True)
	frappe.db.commit()
	return records

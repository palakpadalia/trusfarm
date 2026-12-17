"""Step 2: company setup and masters for the TrusFarm demo.

Run:   bench --site trusfarm.local execute trusfarm_demo.setup.masters.run
Check: bench --site trusfarm.local execute trusfarm_demo.setup.masters.check

Safe to run twice: every record is found by name (or a unique key) and updated, never duplicated.
Everything here is fictional sample data: GSTINs, PAN/IEC, bank details, buyers and suppliers.
"""

import frappe
from frappe.utils import add_days, getdate, nowdate

from trusfarm_demo.setup import customizations

COMPANY = "TrusFarm"
ABBR = "TF"
WAREHOUSE = "Halvad Warehouse"
USD_RATE = 90
MERCHANT_EXPORT_TAX = "GST 0.1% Merchant Export"

# --- fictional identities (sample values, not TrusFarm's real ones) ---
COMPANY_PAN = "AAACD0001A"
BANK = "Kathiawar Trade Bank"  # fictional

GST_STATE_CODE = {"Gujarat": "24"}


def gstin(state, pan, entity="1"):
	"""Build a GSTIN with a valid check digit (standard mod-36 checksum)."""
	chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
	body = f"{GST_STATE_CODE[state]}{pan}{entity}Z"
	total = 0
	for i, ch in enumerate(body):
		p = chars.index(ch) * (2 if i % 2 else 1)
		total += p // 36 + p % 36
	return body + chars[(36 - total % 36) % 36]


# --- masters ---

CUSTOMERS = [
	# name, country, city, state, line1, pincode, contact first, last, email
	("Lionbay Spice Trading Pte Ltd", "Singapore", "Singapore", "", "21 Tuas Avenue 8", "609000", "Wei", "Tan", "purchase.merlion@example.com"),
	("Dunecrest Foodstuff Trading LLC", "United Arab Emirates", "Dubai", "Dubai", "Warehouse 7, Street 12, Al Quoz Industrial 3", "", "Omar", "Saleh", "purchase.gulf@example.com"),
	("Mekora Nut Processing Co Ltd", "Vietnam", "Ho Chi Minh City", "", "12 Nguyen Van Linh, District 7", "700000", "Linh", "Tran", "purchase.saigon@example.com"),
	("Havenkruid Spice Import BV", "Netherlands", "Rotterdam", "South Holland", "Waalhaven Zuidzijde 10", "3089 JB", "Daan", "de Vries", "purchase.rotterdam@example.com"),
	("Bosforia Food Import AS", "Türkiye", "Istanbul", "", "Organize Sanayi Caddesi 5, Tuzla", "34940", "Emre", "Aydin", "purchase.istanbul@example.com"),
	("Garden Harbor Foods Inc", "United States", "Newark", "New Jersey", "100 Doremus Avenue", "07102", "Jordan", "Miller", "purchase.newjersey@example.com"),
]

# name, supplier group, PAN (fictional), city, pincode, email
GOODS_SUPPLIERS = [
	("Kesarvan Agri Traders", "Raw Material", "AABFD1001K", "Unjha", "384170", "sales.agri-a@example.com"),
	("Saurvali Agri Commodities", "Raw Material", "AABFD1002K", "Rajkot", "360003", "sales.agri-b@example.com"),
	("Gondalika Agro Traders", "Raw Material", "AABFD1003K", "Gondal", "360311", "sales.agri-c@example.com"),
	("Tilvara Oilseeds", "Raw Material", "AABCD1004K", "Rajkot", "360002", "sales.oilseeds@example.com"),
	("Girnarva Peanut Mills", "Raw Material", "AABCD1005K", "Junagadh", "362001", "sales.peanut@example.com"),
	("Banasvi Guar Industries", "Raw Material", "AABCD1006K", "Deesa", "385535", "sales.guar@example.com"),
]
SERVICE_SUPPLIERS = [
	("Kutchway Customs Brokers", "CHA", "AABFD2001K", "Mundra", "370421", "ops.cha@example.com"),
	("Anchorvia Freight Forwarders", "Services", "AABCD2002K", "Gandhidham", "370201", "ops.forwarder@example.com"),
	("Bluewake Ocean Lines", "Services", "AABCD2003K", "Gandhidham", "370201", "ops.oceanline@example.com"),
	("Halvadi Roadways", "Services", "AABFD2004K", "Halvad", "363330", "ops.transport@example.com"),
	("Navrakshak Marine Insurance", "Services", "AABCD2005K", "Ahmedabad", "380009", "ops.insurance@example.com"),
	("Analytika Testing Labs", "Services", "AABCD2006K", "Ahmedabad", "380015", "ops.lab@example.com"),
	("Pestora Fumigation Services", "Services", "AABFD2007K", "Gandhidham", "370201", "ops.fumigation@example.com"),
]

# product (item group), HSN (to be confirmed with a CHA), grades, shelf life days, QC template per grade
PRODUCTS = [
	("Cumin Seeds", "09093129", ["Singapore Quality", "Europe Quality", "Gulf Quality"], 730, "Cumin Seeds QC"),
	("Coriander Seeds", "09092190", ["Eagle (Whole and Split)", "Scooter", "Single Parrot", "Double Parrot"], 730, "Coriander Seeds QC"),
	("Fennel Seeds", "09096139", ["Singapore Quality", "USA Quality", "Gulf Quality", "Europe Quality"], 730, "Fennel Seeds QC"),
	("Sesame Seeds", "12074090", ["Hulled", "Natural"], 730, "Sesame Seeds QC"),
	("Peanuts", "12024210", ["Java", "TJ", "Bold", "Blanched"], 365, "Peanuts QC"),
	("Guar Gum", "13023230", ["99.50% Purity", "99.90% Purity"], 730, {"99.50% Purity": "Guar Gum 99.50 QC", "99.90% Purity": "Guar Gum 99.90 QC"}),
]

# QC limits from the TrusFarm brochure. ERPNext checks min <= reading <= max, so a "min only"
# limit gets 100 as its ceiling (values are %), and a "max only" limit gets 0 as its floor.
QC_PARAMETERS = ["Moisture (%)", "Purity (%)", "Admixture (%)", "Total Ash (%)", "Acid Insoluble Ash (%)", "Oil Content (%)", "FFA (%)", "Aflatoxin (ppb)"]
SPICE_QC = [("Moisture (%)", 0, 12), ("Purity (%)", 99, 100), ("Admixture (%)", 0, 1), ("Total Ash (%)", 0, 9), ("Acid Insoluble Ash (%)", 0, 1.5)]
QC_TEMPLATES = {
	"Cumin Seeds QC": SPICE_QC,
	"Coriander Seeds QC": SPICE_QC,
	"Fennel Seeds QC": [("Moisture (%)", 0, 12), ("Purity (%)", 99, 100), ("Admixture (%)", 0, 1), ("Acid Insoluble Ash (%)", 0, 1.25)],
	"Sesame Seeds QC": [("Moisture (%)", 0, 12), ("Purity (%)", 99.9, 100), ("Admixture (%)", 0, 0.1), ("Oil Content (%)", 48, 100), ("FFA (%)", 0, 2)],
	"Peanuts QC": [("Moisture (%)", 0, 7), ("Purity (%)", 99, 100), ("Admixture (%)", 0, 1), ("Oil Content (%)", 42, 50), ("Aflatoxin (ppb)", 0, 15)],
	"Guar Gum 99.50 QC": [("Purity (%)", 99.5, 100), ("Admixture (%)", 0, 0.5)],
	"Guar Gum 99.90 QC": [("Purity (%)", 99.9, 100), ("Admixture (%)", 0, 0.1)],
}

# service item, SAC code (exists in GST HSN Code; to be confirmed with a CHA)
SERVICE_ITEMS = [
	("Transport to Port", "996791"),
	("CHA Charges", "996712"),
	("Sea Freight", "996521"),
	("Marine Insurance", "997136"),
	("Lab Testing", "998346"),
	("Fumigation", "998531"),
]

# port, code (UN/LOCODE style, Indian ports as used on shipping bills), country
PORTS = [
	("Mundra", "INMUN1", "India"),
	("Kandla", "INIXY1", "India"),
	("Singapore", "SGSIN", "Singapore"),
	("Jebel Ali", "AEJEA", "United Arab Emirates"),
	("Ho Chi Minh City", "VNSGN", "Vietnam"),
	("Rotterdam", "NLRTM", "Netherlands"),
	("Istanbul", "TRIST", "Türkiye"),
	("New York", "USNYC", "United States"),
]

# street address per supplier (fictional numbers in each supplier's real town)
SUPPLIER_ADDRESS = {
	"Kesarvan Agri Traders": ("Shop 14, APMC Market Yard", "Unjha-Sidhpur Road"),
	"Saurvali Agri Commodities": ("Shed 22, Bedi Marketing Yard", "Morbi Road"),
	"Gondalika Agro Traders": ("Shop 31, Market Yard", "Gundala Road"),
	"Tilvara Oilseeds": ("Plot 48, Shapar Industrial Area", "Rajkot-Gondal Highway"),
	"Girnarva Peanut Mills": ("Plot 9, GIDC Phase 2", "Dolatpara"),
	"Banasvi Guar Industries": ("Plot 27, GIDC Estate", "Deesa-Palanpur Highway"),
	"Kutchway Customs Brokers": ("Office 204, Port User Building", "Mundra Port Road"),
	"Anchorvia Freight Forwarders": ("Office 305, Plot 112, Sector 8", "Tagore Road"),
	"Bluewake Ocean Lines": ("Office 410, Plot 15", "Sector 9"),
	"Halvadi Roadways": ("Shop 6, Transport Nagar", "Halvad-Dhrangadhra Road"),
	"Navrakshak Marine Insurance": ("Office 702, Sixth Floor", "Ashram Road"),
	"Analytika Testing Labs": ("Unit 11, Second Floor", "Satellite Road"),
	"Pestora Fumigation Services": ("Shed 3, Plot 220", "Sector 10"),
}

CONTAINERS = [f"TRFU{1000000 + i}" for i in range(1, 13)]  # fictional owner code


# --- helpers ---


def log(*args):
	print("  ", *args)


def upsert(doctype, values, name=None, filters=None):
	"""Create the record, or update its plain fields if it exists. Child tables are only set on
	create, so a second run never appends duplicate rows."""
	existing = name if name and frappe.db.exists(doctype, name) else None
	if not existing and filters:
		existing = frappe.db.get_value(doctype, filters, "name")
	if existing:
		doc = frappe.get_doc(doctype, existing)
		changed = False
		for key, value in values.items():
			if isinstance(value, list):
				continue
			if str(doc.get(key) if doc.get(key) is not None else "") != str(value if value is not None else ""):
				doc.set(key, value)
				changed = True
		if changed:
			doc.save()
		return doc
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.insert()
	return doc


def account(name, parent, account_type="", currency="INR"):
	full = f"{name} - {ABBR}"
	upsert(
		"Account",
		{"account_name": name, "parent_account": f"{parent} - {ABBR}", "company": COMPANY, "account_type": account_type, "account_currency": currency, "is_group": 0},
		name=full,
	)
	return full


def linked(doctype, link_doctype, link_name):
	return frappe.get_all("Dynamic Link", filters={"parenttype": doctype, "link_doctype": link_doctype, "link_name": link_name}, pluck="parent")


def address(link_doctype, link_name, values):
	existing = linked("Address", link_doctype, link_name)
	values = {"address_title": link_name, "address_type": "Billing", "is_primary_address": 1, **values}
	if existing:
		return upsert("Address", values, name=existing[0])
	return upsert("Address", {**values, "links": [{"link_doctype": link_doctype, "link_name": link_name}]})


def contact(link_doctype, link_name, first, last, email):
	existing = frappe.db.get_value("Contact Email", {"email_id": email, "parenttype": "Contact"}, "parent")
	values = {"first_name": first, "last_name": last, "is_primary_contact": 1}
	if existing:
		return upsert("Contact", values, name=existing)
	return upsert(
		"Contact",
		{**values, "email_ids": [{"email_id": email, "is_primary": 1}], "links": [{"link_doctype": link_doctype, "link_name": link_name}]},
	)


# --- steps ---


def setup_company():
	print("Company")
	company_gstin = gstin("Gujarat", COMPANY_PAN)
	address(
		"Company",
		COMPANY,
		{
			"address_title": f"{COMPANY} Halvad",
			"address_line1": "Plot 12, GIDC Estate",
			"address_line2": "Halvad-Morbi Highway",
			"city": "Halvad",
			"state": "Gujarat",
			"pincode": "363330",
			"country": "India",
			"gstin": company_gstin,
			"gst_category": "Registered Regular",
			"is_your_company_address": 1,
		},
	)
	upsert(
		"Company",
		{"gstin": company_gstin, "gst_category": "Registered Regular", "pan": COMPANY_PAN, "iec_code": COMPANY_PAN},
		name=COMPANY,
	)
	log("address Halvad, Gujarat 363330; GSTIN", company_gstin, "| PAN/IEC", COMPANY_PAN, "(sample)")

	# warehouse first: items and defaults point at it
	upsert("Warehouse", {"warehouse_name": WAREHOUSE, "company": COMPANY, "city": "Halvad", "state": "Gujarat"}, name=f"{WAREHOUSE} - {ABBR}")

	cost_center = frappe.db.get_value("Company", COMPANY, "cost_center")
	accounts = {
		"duty_drawback_receivable_account": account("Duty Drawback Receivable", "Loans and Advances (Assets)"),
		"duty_drawback_income_account": account("Duty Drawback Income", "Indirect Income"),
		"duty_drawback_cost_center": cost_center,
		"meis_receivable_account": account("RoDTEP Receivable", "Loans and Advances (Assets)"),
		"meis_income_account": account("RoDTEP Income", "Indirect Income"),
		"meis_cost_center": cost_center,
		"igst_export_refund_receivable": account("IGST Export Refund Receivable", "Loans and Advances (Assets)"),
	}
	upsert("Company", accounts, name=COMPANY)
	log("exim company accounts set")

	account("Debtors USD", "Accounts Receivable", "Receivable", "USD")
	# RoDTEP is received as an e-scrip in the ICEGATE ledger, not cash: claims are debited here
	account("RoDTEP Scrip Ledger", "Loans and Advances (Assets)")
	usd_bank = account("EEFC USD Account", "Bank Accounts", "Bank", "USD")
	upsert("Bank", {"bank_name": BANK, "bank_type": "Indian Bank", "swift_number": "KTBKINBBXXX"}, name=BANK)
	upsert(
		"Bank Account",
		{
			"account_name": "EEFC USD",
			"bank": BANK,
			"account": usd_bank,
			"company": COMPANY,
			"is_company_account": 1,
			"bank_account_no": "000000000001",
			"ifs_code": "KTBK0000001",
			"branch_code": "HALVAD-01",
			"branch_address": "Kathiawar Trade Bank, Halvad Branch",
		},
		name=f"EEFC USD - {BANK}",
	)
	log("USD receivable and USD bank account ready")


def setup_settings():
	print("Settings")
	gs = frappe.get_single("GST Settings")
	gs.enable_overseas_transactions = 1
	# demo rule: no GST API calls, no e-invoice, no e-waybill
	gs.enable_api = 0
	gs.enable_e_invoice = 0
	gs.enable_e_waybill = 0
	mapped = {row.uom for row in gs.gst_uom_map}
	for uom, gst_uom in (("MT", "MTS (Metric Ton)"), ("Bag", "BAG (Bags)")):
		if uom not in mapped:
			gs.append("gst_uom_map", {"uom": uom, "gst_uom": gst_uom})
	gs.save()
	log("GST: overseas on; API, e-invoice, e-waybill off; MT -> MTS, Bag -> BAG")

	fy_end = frappe.db.get_value(
		"Fiscal Year", {"year_start_date": ["<=", nowdate()], "year_end_date": [">=", nowdate()], "disabled": 0}, "year_end_date"
	)
	fy_start = frappe.db.get_value("Fiscal Year", {"year_end_date": fy_end}, "year_start_date")
	upsert("LUT Detail", {"lut_no": "AD2404260000001", "date": fy_start, "valid_up_to": fy_end}, name="AD2404260000001")
	log("LUT AD2404260000001 (sample) valid to", fy_end)

	# one rate dated at the start of the year covers every demo date (Accounts Settings allows stale rates)
	upsert(
		"Currency Exchange",
		{"date": fy_start, "from_currency": "USD", "to_currency": "INR", "exchange_rate": USD_RATE, "for_buying": 1, "for_selling": 1},
		filters={"from_currency": "USD", "to_currency": "INR", "date": fy_start},
	)
	ces = frappe.get_single("Currency Exchange Settings")
	if not ces.disabled:
		ces.disabled = 1
		try:
			ces.save()
		except Exception:
			# ERPNext's validate calls the live rate provider even when switching it off. If the
			# provider is unreachable, set the switch alone and drop cached rates, as on_update does.
			frappe.clear_last_message()
			frappe.db.set_single_value("Currency Exchange Settings", "disabled", 1)
			frappe.cache.delete_keys("currency_exchange_rate_")
			log("rate provider unreachable; switched off without the provider test")
	if not frappe.db.get_single_value("Accounts Settings", "allow_stale"):
		accounts_settings = frappe.get_single("Accounts Settings")
		accounts_settings.allow_stale = 1
		accounts_settings.save()
	log(f"1 USD = {USD_RATE} INR from {fy_start}; automatic rate fetching off")


def setup_uoms_and_tax():
	print("UOMs, packing and tax")
	upsert("UOM", {"uom_name": "MT", "category": "Mass", "must_be_whole_number": 0}, name="MT")
	upsert("UOM", {"uom_name": "Bag", "must_be_whole_number": 1}, name="Bag")
	upsert("UOM Conversion Factor", {"category": "Mass", "from_uom": "MT", "to_uom": "Kg", "value": 1000}, filters={"from_uom": "MT", "to_uom": "Kg"})

	upsert("Packing Type", {"packing_type": "Bag"}, name="Bag")
	upsert("Box Type", {"box_type": "PP Bag"}, name="PP Bag")
	upsert("Packaging Material", {"packaging_material": "PP Bag"}, name="PP Bag")
	upsert(
		"Packing Master",
		{"packing_name": "25 kg PP Bag", "packing_type": "Bag", "box_type": "PP Bag", "net_weight_per_box": 25, "gross_box_weight": 25.2},
		name="25 kg PP Bag",
	)
	log("MT (1 MT = 1,000 Kg = 40 bags), Bag, packing 25 kg PP bag (25.2 kg gross, sample)")

	name = f"{MERCHANT_EXPORT_TAX} - {ABBR}"
	if not frappe.db.exists("Item Tax Template", name):
		template = frappe.get_doc(
			{
				"doctype": "Item Tax Template",
				"title": MERCHANT_EXPORT_TAX,
				"company": COMPANY,
				"gst_treatment": "Taxable",
				"gst_rate": 0.1,
				"taxes": [
					{"tax_type": f"Input Tax IGST - {ABBR}", "tax_rate": 0.1},
					{"tax_type": f"Input Tax CGST - {ABBR}", "tax_rate": 0.05},
					{"tax_type": f"Input Tax SGST - {ABBR}", "tax_rate": 0.05},
				],
			}
		)
		try:
			template.insert()
		except Exception:
			print("\n!! India Compliance rejected the 0.1% template. Stopping here; see the error below.\n")
			raise
	log("item tax template", name)


EXPORT_TAX_CATEGORY = "Export (LUT)"


def setup_parties():
	print("Customers and suppliers")
	upsert("Customer Group", {"customer_group_name": "Export Buyers", "parent_customer_group": "All Customer Groups"}, name="Export Buyers")
	# Overseas buyers get their own tax category. Exports under LUT carry no GST (India Compliance
	# clears the taxes), and the category keeps the purchase-side 0.1% item tax template, which has
	# no category, off sales lines (erpnext stock/get_item_details.py _get_item_tax_template).
	tax_category = {"title": EXPORT_TAX_CATEGORY}
	if frappe.get_meta("Tax Category").has_field("is_inter_state"):
		tax_category["is_inter_state"] = 1
	upsert("Tax Category", tax_category, name=EXPORT_TAX_CATEGORY)
	for name, country, city, state, line1, pincode, first, last, email in CUSTOMERS:
		upsert(
			"Customer",
			{
				"customer_name": name,
				"customer_type": "Company",
				"customer_group": "Export Buyers",
				"territory": "Rest Of The World",
				"default_currency": "USD",
				"gst_category": "Overseas",
				"tax_category": EXPORT_TAX_CATEGORY,
				"payment_terms": "30% Advance, 70% Against BL",
				"accounts": [{"company": COMPANY, "account": f"Debtors USD - {ABBR}"}],
			},
			name=name,
		)
		addr = address("Customer", name, {"address_line1": line1, "city": city, "state": state, "pincode": pincode, "country": country, "gst_category": "Overseas", "is_shipping_address": 1})
		cont = contact("Customer", name, first, last, email)
		upsert("Customer", {"customer_primary_address": addr.name, "customer_primary_contact": cont.name}, name=name)
	log(len(CUSTOMERS), "customers (USD, overseas address and contact)")

	for rows in (GOODS_SUPPLIERS, SERVICE_SUPPLIERS):
		for name, group, pan, city, pincode, email in rows:
			supplier_gstin = gstin("Gujarat", pan)
			upsert(
				"Supplier",
				{"supplier_name": name, "supplier_group": group, "country": "India", "gstin": supplier_gstin, "gst_category": "Registered Regular", "default_currency": "INR"},
				name=name,
			)
			addr = address(
				"Supplier",
				name,
				{"address_line1": SUPPLIER_ADDRESS[name][0], "address_line2": SUPPLIER_ADDRESS[name][1], "city": city, "state": "Gujarat", "pincode": pincode, "country": "India", "gstin": supplier_gstin, "gst_category": "Registered Regular"},
			)
			cont = contact("Supplier", name, "Sales", "Desk", email)
			upsert("Supplier", {"supplier_primary_address": addr.name, "supplier_primary_contact": cont.name}, name=name)
	log(len(GOODS_SUPPLIERS), "goods suppliers and", len(SERVICE_SUPPLIERS), "service suppliers (Gujarat, fictional GSTINs)")


def setup_payment_terms():
	print("Payment terms")
	upsert("Mode of Payment", {"mode_of_payment": "Letter of Credit", "type": "Bank", "enabled": 1}, name="Letter of Credit")
	# (name, portion %, mode, description, credit days after invoice date)
	# ERPNext refuses two schedule lines with the same due date, so the BL line needs its own.
	# 7 days is a SAMPLE for the time to get the BL copy to the buyer; template rows cannot use
	# exim's "Day(s) after bl date" option (only Payment Term has it).
	terms = [
		("30% Advance by T/T", 30, "Wire Transfer", "30% advance by telegraphic transfer", 0),
		("70% Against BL Copy", 70, "Wire Transfer", "70% against copy of the Bill of Lading", 7),
		("L/C at Sight", 100, "Letter of Credit", "100% by letter of credit at sight", 0),
	]
	for name, portion, mode, description, days in terms:
		upsert(
			"Payment Term",
			{"payment_term_name": name, "invoice_portion": portion, "mode_of_payment": mode, "due_date_based_on": "Day(s) after invoice date", "credit_days": days, "description": description},
			name=name,
		)
	for name, rows in (("30% Advance, 70% Against BL", terms[:2]), ("L/C at Sight", terms[2:])):
		lines = [
			{"payment_term": t[0], "invoice_portion": t[1], "mode_of_payment": t[2], "due_date_based_on": "Day(s) after invoice date", "credit_days": t[4], "description": t[3]}
			for t in rows
		]
		template = upsert("Payment Terms Template", {"template_name": name, "terms": lines}, name=name)
		# rows are rebuilt from this list on every run, so a changed term reaches the template
		if [(r.payment_term, r.credit_days) for r in template.terms] != [(l["payment_term"], l["credit_days"]) for l in lines]:
			template.set("terms", lines)
			template.save()
	log("templates: 30% Advance, 70% Against BL | L/C at Sight")


def setup_quality():
	print("Quality inspection templates")
	for parameter in QC_PARAMETERS:
		upsert("Quality Inspection Parameter", {"parameter": parameter}, name=parameter)
	for name, rows in QC_TEMPLATES.items():
		upsert(
			"Quality Inspection Template",
			{
				"quality_inspection_template_name": name,
				"item_quality_inspection_parameter": [
					{"specification": spec, "numeric": 1, "min_value": lo, "max_value": hi} for spec, lo, hi in rows
				],
			},
			name=name,
		)
	log(len(QC_TEMPLATES), "templates with", len(QC_PARAMETERS), "parameters")


def setup_items():
	print("Items")
	# v16 refuses Has Batch No on an item until batches are switched on in Stock Settings
	stock_settings = frappe.get_single("Stock Settings")
	if not stock_settings.enable_serial_and_batch_no_for_item:
		stock_settings.enable_serial_and_batch_no_for_item = 1
		stock_settings.save()
		log("Stock Settings: serial / batch numbers switched on")
	tax_template = f"{MERCHANT_EXPORT_TAX} - {ABBR}"
	count = 0
	for product, hsn, grades, shelf_days, qc in PRODUCTS:
		upsert("Item Group", {"item_group_name": product, "parent_item_group": "All Item Groups", "is_group": 0}, name=product)
		for grade in grades:
			code = f"{product} - {grade}"
			upsert(
				"Item",
				{
					"item_code": code,
					"item_name": code,
					"item_group": product,
					"variety": grade,
					"description": f"{code}. Packing: 25 kg PP bag (sample).",
					"stock_uom": "MT",
					"sales_uom": "MT",
					"purchase_uom": "MT",
					"is_stock_item": 1,
					"is_sales_item": 1,
					"is_purchase_item": 1,
					"include_item_in_manufacturing": 0,
					"gst_hsn_code": hsn,
					"country_of_origin": "India",
					"weight_per_unit": 1000,
					"weight_uom": "Kg",
					"has_batch_no": 1,
					"create_new_batch": 1,
					"batch_number_series": "TF-.YY.-.#####",
					"has_expiry_date": 1,
					"shelf_life_in_days": shelf_days,
					"meis_rate": 1,  # RODTEP%: SAMPLE rate
					"quality_inspection_template": qc[grade] if isinstance(qc, dict) else qc,
					# every lot is tested on receipt; ERPNext allows a QI on a receipt only with this on
					"inspection_required_before_purchase": 1,
					"uoms": [{"uom": "MT", "conversion_factor": 1}, {"uom": "Kg", "conversion_factor": 0.001}, {"uom": "Bag", "conversion_factor": 0.025}],
					"taxes": [{"item_tax_template": tax_template}],
					"item_defaults": [{"company": COMPANY, "default_warehouse": f"{WAREHOUSE} - {ABBR}"}],
				},
				name=code,
			)
			count += 1
	log(count, "stock items in", len(PRODUCTS), "item groups")

	for name, sac in SERVICE_ITEMS:
		upsert(
			"Item",
			{
				"item_code": name,
				"item_name": name,
				"item_group": "Services",
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"is_sales_item": 0,
				"is_purchase_item": 1,
				"include_item_in_manufacturing": 0,
				"gst_hsn_code": sac,
			},
			name=name,
		)
	log(len(SERVICE_ITEMS), "service items (non-stock)")


def setup_logistics():
	print("Ports, incoterms, containers")
	for port, code, country in PORTS:
		upsert("Port Details", {"port_name": port, "port_code": code, "country": country}, name=port)
	cfr = frappe.get_doc("Incoterm", "CFR")
	if "CNF" not in (cfr.description or ""):
		cfr.description = ((cfr.description or "").strip() + "\n\nThe TrusFarm brochure calls this CNF.").strip()
		cfr.save()
	for container in CONTAINERS:
		upsert("Container", {"container_no": container, "enable": 1, "remarks": ""}, name=container)
	log(len(PORTS), "ports; FOB, CFR (CNF), CIF; ", len(CONTAINERS), "containers")


def run():
	frappe.flags.mute_emails = True
	customizations.apply()
	setup_company()
	setup_uoms_and_tax()  # before settings: the GST unit map links to MT and Bag
	setup_settings()
	setup_payment_terms()
	setup_parties()
	setup_quality()
	setup_items()
	setup_logistics()
	frappe.db.commit()
	print("\nDone. Now run the check.")


# --- check ---


def check():
	rows = []

	def add(name, ok, detail):
		rows.append((name, "PASS" if ok else "FAIL", detail))

	customer_names = [c[0] for c in CUSTOMERS]
	got = frappe.get_all("Customer", filters={"name": ["in", customer_names], "default_currency": "USD", "gst_category": "Overseas"}, pluck="name")
	with_addr = [c for c in got if frappe.db.get_value("Customer", c, "customer_primary_address") and frappe.db.get_value("Customer", c, "customer_primary_contact")]
	add("Customers (USD, address, contact)", len(with_addr) == 6, f"{len(with_addr)} / 6")
	lut_buyers = frappe.db.count("Customer", {"name": ["in", customer_names], "tax_category": EXPORT_TAX_CATEGORY})
	add("Customers on tax category Export (LUT)", lut_buyers == 6, f"{lut_buyers} / 6")

	for label, rows_def in (("Goods suppliers", GOODS_SUPPLIERS), ("Service suppliers", SERVICE_SUPPLIERS)):
		names = [r[0] for r in rows_def]
		valid = [n for n in names if frappe.db.get_value("Supplier", n, "gstin")]
		add(label, len(valid) == len(names), f"{len(valid)} / {len(names)} with GSTIN")

	item_groups = [p[0] for p in PRODUCTS]
	stock_items = frappe.get_all("Item", filters={"item_group": ["in", item_groups], "is_stock_item": 1, "stock_uom": "MT", "has_batch_no": 1, "has_expiry_date": 1}, fields=["name", "meis_rate", "variety", "quality_inspection_template", "gst_hsn_code"])
	add("Item groups", frappe.db.count("Item Group", {"name": ["in", item_groups]}) == 6, f"{frappe.db.count('Item Group', {'name': ['in', item_groups]})} / 6")
	add("Stock items (MT, batch, expiry)", len(stock_items) == 19, f"{len(stock_items)} / 19")
	add("Items with RoDTEP 1%, grade, QC template, HSN", all(i.meis_rate == 1 and i.variety and i.quality_inspection_template and i.gst_hsn_code for i in stock_items) and len(stock_items) == 19, "all 19" if len(stock_items) == 19 else "-")
	add("Service items (non-stock)", frappe.db.count("Item", {"name": ["in", [s[0] for s in SERVICE_ITEMS]], "is_stock_item": 0}) == 6, f"{frappe.db.count('Item', {'name': ['in', [s[0] for s in SERVICE_ITEMS]], 'is_stock_item': 0})} / 6")

	templates = frappe.get_all("Quality Inspection Template", filters={"name": ["in", list(QC_TEMPLATES)]}, pluck="name")
	groups = {t.split(" QC")[0].replace(" 99.50", "").replace(" 99.90", "") for t in templates}
	add("QC templates (6 product groups)", len(templates) == 7 and len(groups) == 6, f"{len(templates)} templates in {len(groups)} groups")

	add("Ports", frappe.db.count("Port Details", {"name": ["in", [p[0] for p in PORTS]]}) == 8, f"{frappe.db.count('Port Details', {'name': ['in', [p[0] for p in PORTS]]})} / 8")
	add("Incoterms FOB, CFR, CIF", all(frappe.db.exists("Incoterm", c) for c in ("FOB", "CFR", "CIF")), "CFR noted as CNF")
	add("Warehouse", bool(frappe.db.exists("Warehouse", f"{WAREHOUSE} - {ABBR}")), f"{WAREHOUSE} - {ABBR}")
	add("Payment terms templates", all(frappe.db.exists("Payment Terms Template", t) for t in ("30% Advance, 70% Against BL", "L/C at Sight")), "2 / 2")
	add("Containers", frappe.db.count("Container", {"name": ["in", CONTAINERS]}) == 12, f"{frappe.db.count('Container', {'name': ['in', CONTAINERS]})} / 12")
	add("UOMs MT and Bag, mapped to GST", all(frappe.db.exists("UOM", u) for u in ("MT", "Bag")) and frappe.db.count("GST UOM Map", {"uom": ["in", ["MT", "Bag"]]}) == 2, "MT -> MTS, Bag -> BAG")
	add("0.1% merchant export tax", bool(frappe.db.exists("Item Tax Template", f"{MERCHANT_EXPORT_TAX} - {ABBR}")), f"{MERCHANT_EXPORT_TAX} - {ABBR}")

	company = frappe.get_doc("Company", COMPANY)
	for field in ("meis_receivable_account", "meis_income_account", "meis_cost_center", "duty_drawback_receivable_account", "duty_drawback_income_account", "duty_drawback_cost_center", "igst_export_refund_receivable"):
		add(f"Company.{field}", bool(company.get(field)), company.get(field) or "not set")
	add("USD receivable account", frappe.db.get_value("Account", f"Debtors USD - {ABBR}", "account_currency") == "USD", f"Debtors USD - {ABBR}")
	add("USD bank account", frappe.db.get_value("Account", f"EEFC USD Account - {ABBR}", "account_currency") == "USD" and bool(frappe.db.exists("Bank Account", f"EEFC USD - {BANK}")), f"EEFC USD - {BANK}")

	gs = frappe.get_single("GST Settings")
	add("GST: overseas on", gs.enable_overseas_transactions == 1, "")
	add("GST: API, e-invoice, e-waybill off", not (gs.enable_api or gs.enable_e_invoice or gs.enable_e_waybill), f"api={gs.enable_api} einv={gs.enable_e_invoice} ewb={gs.enable_e_waybill}")
	lut = frappe.get_all("LUT Detail", fields=["name", "valid_up_to"])
	add("LUT valid to year end", any(getdate(l.valid_up_to) >= getdate(nowdate()) for l in lut), ", ".join(f"{l.name} to {l.valid_up_to}" for l in lut))

	from erpnext.setup.utils import get_exchange_rate

	rates = {d: get_exchange_rate("USD", "INR", d) for d in (add_days(nowdate(), -120), nowdate(), add_days(nowdate(), 60))}
	add("1 USD = 90 INR on demo dates", all(r == USD_RATE for r in rates.values()), ", ".join(f"{d}: {r}" for d, r in rates.items()))
	add("Automatic rate fetching off", frappe.db.get_single_value("Currency Exchange Settings", "disabled") == 1, "")
	need_from, need_to = getdate(add_days(nowdate(), -120)), getdate(add_days(nowdate(), 60))
	covered = all(
		frappe.db.exists("Fiscal Year", {"year_start_date": ["<=", d], "year_end_date": [">=", d], "disabled": 0}) for d in (need_from, need_to)
	)
	add("Fiscal year covers -120 / +60 days", covered, f"{need_from} to {need_to}")
	add("Item.variety (Grade) field", frappe.get_meta("Item").has_field("variety"), "fetched into Export Shipment Item.variety")

	width = max(len(r[0]) for r in rows)
	for name, result, detail in rows:
		print(f"{result}  {name.ljust(width)}  {detail}")
	failed = [r for r in rows if r[1] == "FAIL"]
	print(f"\n{len(rows) - len(failed)} passed, {len(failed)} failed")

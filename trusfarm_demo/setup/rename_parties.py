"""Rename the first-cut "Demo ..." customers and suppliers to realistic fictional names.

Run: bench --site trusfarm.local execute trusfarm_demo.setup.rename_parties.run

Safe to run twice: a party is renamed only while its old name exists and the new one does not.
Uses frappe.rename_doc, so every link to the party (addresses, contacts, transactions) follows.
Their address and contact records are renamed too, since their IDs carry the party name."""

import frappe

CUSTOMERS = {
	"Merlion Demo Spices": "Lionbay Spice Trading Pte Ltd",
	"Gulf Demo Foods": "Dunecrest Foodstuff Trading LLC",
	"Saigon Demo Nuts": "Mekora Nut Processing Co Ltd",
	"Rotterdam Demo Spices": "Havenkruid Spice Import BV",
	"Istanbul Demo Foods": "Bosforia Food Import AS",
	"New Jersey Demo Foods": "Garden Harbor Foods Inc",
}

SUPPLIERS = {
	"Demo Agri Traders A": "Kesarvan Agri Traders",
	"Demo Agri Traders B": "Saurvali Agri Commodities",
	"Demo Agri Traders C": "Gondalika Agro Traders",
	"Demo Oilseeds": "Tilvara Oilseeds",
	"Demo Peanut Mills": "Girnarva Peanut Mills",
	"Demo Guar Industries": "Banasvi Guar Industries",
	"Demo CHA Services": "Kutchway Customs Brokers",
	"Demo Freight Forwarders": "Anchorvia Freight Forwarders",
	"Demo Ocean Line": "Bluewake Ocean Lines",
	"Demo Transport": "Halvadi Roadways",
	"Demo Marine Insurance": "Navrakshak Marine Insurance",
	"Demo Test Lab": "Analytika Testing Labs",
	"Demo Fumigation Services": "Pestora Fumigation Services",
}

# address lines that said "Demo" (shown on prints)
ADDRESS_LINES = {
	"21 Demo Industrial Road": "21 Tuas Avenue 8",
	"Warehouse 7, Demo Street, Al Quoz": "Warehouse 7, Street 12, Al Quoz Industrial 3",
	"12 Demo Street, District 7": "12 Nguyen Van Linh, District 7",
	"Demohaven 10": "Waalhaven Zuidzijde 10",
	"Demo Caddesi 5, Tuzla": "Organize Sanayi Caddesi 5, Tuzla",
	"100 Demo Avenue": "100 Doremus Avenue",
	"Demo Market Yard": "Market Yard",
}


def rename_party(doctype, title_field, old, new):
	if not frappe.db.exists(doctype, old) or frappe.db.exists(doctype, new):
		return False
	frappe.rename_doc(doctype, old, new, force=True, show_alert=False)
	doc = frappe.get_doc(doctype, new)
	doc.set(title_field, new)
	doc.save()

	for address in frappe.get_all("Dynamic Link", filters={"parenttype": "Address", "link_doctype": doctype, "link_name": new}, pluck="parent"):
		addr = frappe.get_doc("Address", address)
		addr.address_title = new
		addr.address_line1 = ADDRESS_LINES.get(addr.address_line1, addr.address_line1)
		addr.save()
		wanted = address.replace(old, new)
		if wanted != address and not frappe.db.exists("Address", wanted):
			frappe.rename_doc("Address", address, wanted, force=True, show_alert=False)

	for contact in frappe.get_all("Dynamic Link", filters={"parenttype": "Contact", "link_doctype": doctype, "link_name": new}, pluck="parent"):
		wanted = contact.replace(old, new)
		if wanted != contact and not frappe.db.exists("Contact", wanted):
			frappe.rename_doc("Contact", contact, wanted, force=True, show_alert=False)
	return True


def run():
	renamed = 0
	for old, new in CUSTOMERS.items():
		renamed += rename_party("Customer", "customer_name", old, new)
	for old, new in SUPPLIERS.items():
		renamed += rename_party("Supplier", "supplier_name", old, new)
	frappe.db.commit()
	print(f"renamed {renamed} parties")

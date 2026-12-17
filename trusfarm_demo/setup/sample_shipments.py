"""Sample Export Shipments to click through the document tracker in the browser.

Run:    bench --site trusfarm.local execute trusfarm_demo.setup.sample_shipments.run
Remove: bench --site trusfarm.local execute trusfarm_demo.setup.sample_shipments.remove

Safe to run twice: each sample is found by its Remarks tag and only created once. Dates are
relative to the day the script first runs. No Sales Order is linked (that comes in step 5).
"""

import frappe
from frappe.utils import add_days, today

TAG = "Sample for the document tracker"

# key, customer, item, incoterm, loading offset (days from today), ETD offset, documents marked received
SAMPLES = [
	("A", "Lionbay Spice Trading Pte Ltd", "Peanuts - Java", "CIF", 10, 13, ["Proforma Invoice", "Shipping Instructions"]),
	("B", "Garden Harbor Foods Inc", "Cumin Seeds - Singapore Quality", "CFR", -10, -8, ["Proforma Invoice"]),
	("C", "Dunecrest Foodstuff Trading LLC", "Guar Gum - 99.50% Purity", "FOB", 15, 17, []),
]


def find(key):
	return frappe.db.get_value("Export Shipment", {"remarks": f"{TAG} ({key})"}, "name")


def run():
	for key, customer, item, incoterm, loading, etd, received in SAMPLES:
		name = find(key)
		if name:
			print(f"{key}: {name} already exists")
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Export Shipment",
				"company": "TrusFarm",
				"customer": customer,
				"incoterm": incoterm,
				"port_of_loading": "Mundra",
				"loading_date": add_days(today(), loading),
				"etd": add_days(today(), etd),
				"cha": "Kutchway Customs Brokers",
				"freight_forwarder": "Anchorvia Freight Forwarders",
				"remarks": f"{TAG} ({key})",
				"items": [{"item_code": item, "qty": 20}],
			}
		).insert()
		if received:
			for row in doc.required_documents:
				if row.document_type in received:
					row.tracker_status = "Final Received"
			doc.save()
		print(f"{key}: {doc.name} | {customer} | {item} | {incoterm} | {len(doc.required_documents)} documents | {doc.document_status} | {doc.document_summary}")
	frappe.db.commit()


def remove():
	for key, *_ in SAMPLES:
		name = find(key)
		if name:
			frappe.delete_doc("Export Shipment", name)
			print(f"{key}: deleted {name}")
	frappe.db.commit()

"""Container Loading Sheets for the sample orders, so the list and the shipment's Logistics tab
are not empty.

One sheet per shipment that has started loading (TF-01 to TF-06 and TF-08), submitted through
exim's own Container Loading Sheet: same container and seal as the shipment, its item in 25 kg PP
bags (quantity in MT x 40 bags), every checklist point answered. Submitting lets exim write the
bags and weights back onto the shipment's container row. TF-07 only loads in 5 days, so it gets a
draft sheet (its plan). Each sheet carries the order's Demo Ref, so `demo-data reset` removes it.

Safe to run twice: a shipment that already has a sheet is skipped.
"""

import frappe
from frappe.utils import add_days, cint, flt, get_datetime, getdate

from trusfarm_demo.demo.mock_data import STAGES, day, log, tagged

PACKING = "25 kg PP Bag"
CONTAINER_TYPE = "20' GP"
CHECKLIST_TEMPLATE = "Standard Loading Checklist"
LOADING_PLACE = "TrusFarm warehouse, Halvad"
# fictional Gujarat truck numbers, one per order
VEHICLES = {
	"TF-01": "GJ-36-T-4412", "TF-02": "GJ-36-T-4413", "TF-03": "GJ-36-T-5120", "TF-04": "GJ-36-T-5121",
	"TF-05": "GJ-36-T-6034", "TF-06": "GJ-36-T-6035", "TF-07": "GJ-36-T-7208", "TF-08": "GJ-36-T-7209",
}


def run():
	frappe.flags.mute_emails = True
	box_weight = flt(frappe.db.get_value("Packing Master", PACKING, "net_weight_per_box")) or 25
	for es in frappe.get_all(
		"Export Shipment",
		filters={"demo_ref": ["in", list(VEHICLES)]},
		fields=["name", "demo_ref", "status", "loading_date", "sales_order"],
		order_by="name",
	):
		if frappe.db.exists("Container Loading Sheet", {"export_shipment": es.name, "docstatus": ["<", 2]}):
			continue
		planned = not es.loading_date
		load_day = getdate(es.loading_date) if es.loading_date else getdate(day(STAGES.get(es.demo_ref, {}).get("planned_loading") or 5))
		shipment = frappe.get_doc("Export Shipment", es.name)
		if not shipment.containers:
			continue
		row = shipment.containers[0]
		item = shipment.items[0] if shipment.get("items") else None
		item_code = (item.item_code if item else None) or row.item_code
		qty_kg = flt(item.qty if item else 0) * 1000 or flt(row.net_weight)
		bags = cint(round(qty_kg / box_weight))
		batch = frappe.db.get_value("Batch", {"item": item_code, "demo_ref": es.demo_ref}, "name")
		start = get_datetime(f"{load_day} 09:00:00")
		with tagged(es.demo_ref):
			sheet = frappe.get_doc(
				{
					"doctype": "Container Loading Sheet",
					"date": load_day,
					"export_shipment": es.name,
					"container": row.container,
					"container_type": row.container_type or CONTAINER_TYPE,
					"seal_no": row.seal_no,
					"vehicle_no": VEHICLES[es.demo_ref],
					"loading_location": LOADING_PLACE,
					"loading_supervisor": "Warehouse supervisor",
					"lot_no": batch or f"{es.demo_ref}-LOT-1",
					"loading_start_time": start,
					"loading_end_time": start.replace(hour=13, minute=30),
					"photos_videos": "Yes",
					"container_fumigation": 1,
					"checklist_template": CHECKLIST_TEMPLATE,
					"items": [
						{
							"item_code": item_code,
							"packing": PACKING,
							"no_of_boxes": bags,
							"lot_no": batch or f"{es.demo_ref}-LOT-1",
							"pack_date": add_days(load_day, -1),
						}
					],
					"remarks": "Planned loading" if planned else None,
				}
			)
			sheet.insert(ignore_permissions=True)
			if planned:
				log(es.demo_ref, f"Container Loading Sheet {sheet.name}: draft, loading planned {load_day}")
			else:
				for point in sheet.checklist:
					point.status = "Yes"
				sheet.save(ignore_permissions=True)
				sheet.submit()
				log(es.demo_ref, f"Container Loading Sheet {sheet.name}: {bags} bags, {sheet.total_net_weight:,.0f} kg net, submitted")
		frappe.db.commit()

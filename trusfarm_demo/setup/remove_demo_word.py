"""Remove the word "demo" from everything a user can see on the site (17 Dec 2026).

- module "TrusFarm Demo" -> "TrusFarm Export" (folder moved to trusfarm_export in the app)
- bank "Demo Bank" -> "Kathiawar Trade Bank" (fictional), with its bank account
- containers DEMU1000001..12 -> TRFU1000001..12 (fictional owner code)
- supplier address text cached on the Supplier refreshed from the Address

Transactions that mention the old names are rebuilt afterwards with `demo-data reset` and
`demo-data create`, so they are made again by normal documents. Safe to run twice.
Run: bench --site trusfarm.local execute trusfarm_demo.setup.remove_demo_word.run
"""

import frappe
from frappe.contacts.doctype.address.address import get_address_display

OLD_MODULE, NEW_MODULE = "TrusFarm Demo", "TrusFarm Export"
OLD_BANK, NEW_BANK = "Demo Bank", "Kathiawar Trade Bank"
META_WITH_MODULE = ["DocType", "Report", "Page", "Print Format", "Custom Field", "Property Setter", "Workspace",
	"Dashboard Chart", "Number Card", "Notification", "Server Script", "Client Script", "Web Form"]


def run():
	frappe.set_user("Administrator")
	module()
	bank()
	containers()
	supplier_addresses()
	frappe.db.commit()
	frappe.clear_cache()
	print("done")


def module():
	if not frappe.db.exists("Module Def", NEW_MODULE):
		frappe.get_doc({"doctype": "Module Def", "module_name": NEW_MODULE, "app_name": "trusfarm_demo"}).insert()
	for dt in META_WITH_MODULE:
		if frappe.db.exists("DocType", dt) and frappe.get_meta(dt).has_field("module"):
			frappe.db.sql(f"update `tab{dt}` set module = %s where module = %s", (NEW_MODULE, OLD_MODULE))
	if frappe.db.exists("Module Def", OLD_MODULE):
		# a plain delete: Module Def.on_trash would also delete the module folder from the app
		frappe.db.delete("Module Def", OLD_MODULE)


def bank():
	if frappe.db.exists("Bank", OLD_BANK) and not frappe.db.exists("Bank", NEW_BANK):
		frappe.rename_doc("Bank", OLD_BANK, NEW_BANK, force=True)
	old_account, new_account = f"EEFC USD - {OLD_BANK}", f"EEFC USD - {NEW_BANK}"
	if frappe.db.exists("Bank Account", old_account) and not frappe.db.exists("Bank Account", new_account):
		frappe.rename_doc("Bank Account", old_account, new_account, force=True)
	if frappe.db.exists("Bank", NEW_BANK):
		b = frappe.get_doc("Bank", NEW_BANK)
		b.bank_name, b.swift_number = NEW_BANK, "KTBKINBBXXX"
		b.save()
	if frappe.db.exists("Bank Account", new_account):
		a = frappe.get_doc("Bank Account", new_account)
		a.update({"ifs_code": "KTBK0000001", "branch_code": "HALVAD-01", "branch_address": f"{NEW_BANK}, Halvad Branch"})
		a.save()


def containers():
	for i in range(1, 13):
		old, new = f"DEMU{1000000 + i}", f"TRFU{1000000 + i}"
		if frappe.db.exists("Container", old) and not frappe.db.exists("Container", new):
			frappe.rename_doc("Container", old, new, force=True)
		if frappe.db.exists("Container", new):
			c = frappe.get_doc("Container", new)
			if (c.get("remarks") or "").lower().startswith("demo"):
				c.remarks = ""
				c.save()


def supplier_addresses():
	for s in frappe.get_all("Supplier", filters={"primary_address": ["like", "%Demo%"]}, fields=["name", "supplier_primary_address"]):
		if s.supplier_primary_address:
			frappe.db.set_value("Supplier", s.name, "primary_address", get_address_display(s.supplier_primary_address))

import frappe
from frappe.model.document import Document


class TrusFarmExportSettings(Document):
	def validate(self):
		if self.gst_warning_days > self.gst_export_days:
			frappe.throw(frappe._("GST Warning Days cannot be more than GST Export Days."))

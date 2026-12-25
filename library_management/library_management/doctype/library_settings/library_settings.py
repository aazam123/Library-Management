import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class LibrarySettings(Document):
	def validate(self):
		if cint(self.hold_days) < 1:
			frappe.throw(_("Hold Days must be at least 1."))
		for fieldname in ("portal_page_size", "portal_requests_per_hour", "portal_notice_limit"):
			if cint(self.get(fieldname)) < 1:
				frappe.throw(_("{0} must be at least 1.").format(_(self.meta.get_label(fieldname))))

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from library_management.constants import DocTypes


class LibraryMembership(Document):
	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be before From Date"))

	def before_submit(self):
		overlap = frappe.db.exists(
			DocTypes.MEMBERSHIP,
			{
				"member": self.member,
				"docstatus": 1,
				"name": ("!=", self.name),
				"from_date": ("<=", self.to_date),
				"to_date": (">=", self.from_date),
			},
		)
		if overlap:
			frappe.throw(
				_("Member {0} already has an active membership {1} overlapping this period").format(
					self.member, overlap
				)
			)

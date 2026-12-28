import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from library_management.constants import ChargeStatus, DocTypes
from library_management.fines import refresh_member_outstanding


class LibraryDamageCharge(Document):
	def validate(self):
		# Amending copies every field, so clear the ones only a submit may set
		self.status = ChargeStatus.DRAFT
		self.stock_entry = None

		if cint(self.quantity) <= 0:
			frappe.throw(_("Quantity must be greater than zero."))
		if flt(self.charge_amount) <= 0:
			frappe.throw(_("Charge Amount must be greater than zero."))

	def on_submit(self):
		self.db_set({"stock_entry": self.create_stock_entry(), "status": ChargeStatus.CHARGED})
		refresh_member_outstanding(self.library_member)

	def on_cancel(self):
		frappe.get_doc(DocTypes.STOCK_ENTRY, self.stock_entry).cancel()
		self.db_set("status", ChargeStatus.CANCELLED)
		refresh_member_outstanding(self.library_member)

	def create_stock_entry(self):
		"""Library Stock Entry checks the copies and moves the Book's counters; a failure undoes the charge."""
		entry = frappe.get_doc(
			{
				"doctype": DocTypes.STOCK_ENTRY,
				"book": self.book,
				"entry_type": self.damage_type,
				"quantity": self.quantity,
				"entry_date": self.charge_date,
				"remarks": _("Against Damage Charge {0} ({1})").format(self.name, self.library_member),
			}
		)
		entry.insert()
		entry.submit()
		return entry.name

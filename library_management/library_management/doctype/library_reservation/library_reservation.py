import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import formatdate, nowdate

from library_management.constants import BookStatus, DocTypes, ReservationStatus, TxType
from library_management.holds import refresh_hold


class LibraryReservation(Document):
	def validate(self):
		# Lock the Book so two reservations or an Issue cannot slip past the checks below together
		status = frappe.db.get_value(DocTypes.BOOK, self.book, "status", for_update=True)

		if frappe.db.get_value(
			DocTypes.RESERVATION,
			{
				"book": self.book,
				"member": self.member,
				"docstatus": 1,
				"status": ReservationStatus.RESERVED,
				"name": ("!=", self.name),
			},
			for_update=True,
		):
			frappe.throw(_("Member {0} already has an active reservation for {1}.").format(self.member, self.book))

		if status == BookStatus.ISSUED:
			holder = frappe.db.get_value(
				DocTypes.TRANSACTION,
				{"book": self.book, "type": TxType.ISSUE, "docstatus": 1},
				"member",
				order_by="date desc, creation desc",
			)
			if holder == self.member:
				frappe.throw(_("Member {0} already has {1}.").format(self.member, self.book))

	def before_submit(self):
		# Queue position is the day of submission; system fields are never taken from the client
		self.reservation_date = nowdate()
		self.status = ReservationStatus.RESERVED
		self.expiry_date = None
		self.fulfilled_by = None

	def on_submit(self):
		refresh_hold(self.book)
		self.reload()
		if self.expiry_date:
			frappe.msgprint(
				_("Book {0} is on the shelf and held for {1} until {2}.").format(
					self.book, self.member, formatdate(self.expiry_date)
				),
				indicator="blue",
			)

	def on_cancel(self):
		self.db_set("status", ReservationStatus.CANCELLED)
		refresh_hold(self.book)

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

from library_management.constants import BookStatus, DocTypes, TransferStatus

# Shown as the source of a book that has no location yet; the Book itself keeps an empty location
UNASSIGNED = "Unassigned"


class LibraryBookTransfer(Document):
	"""Moves a Book, with all its copies, to another location.

	Issues and Returns work on the whole Book and not on single copies, so a transfer does too.
	"""

	def validate(self):
		self.status = TransferStatus.DRAFT
		if getdate(self.transfer_date) > getdate(nowdate()):
			# Submitting moves the book at once
			frappe.throw(_("Transfer Date cannot be in the future."))

		self.target_location = " ".join((self.target_location or "").split())
		if not self.target_location:
			frappe.throw(_("Target Location is required."))

		book = self.get_locked_book()
		if book.status == BookStatus.ISSUED:
			frappe.throw(_("Book {0} is currently Issued and cannot be transferred.").format(self.book))

		# Runs on submit as well, so a draft saved before another transfer still records the real source
		self.source_location = book.location or UNASSIGNED
		if is_same_location(self.target_location, self.source_location):
			frappe.throw(_("Target Location must be different from Source Location."))

	def on_submit(self):
		self.set_book_location(self.target_location)
		self.db_set("status", TransferStatus.TRANSFERRED)

	def before_cancel(self):
		current = self.get_locked_book().location or UNASSIGNED
		if not is_same_location(current, self.target_location):
			frappe.throw(
				_("Book {0} is now at {1}, not {2}. Cancel its later transfer first.").format(
					self.book, current, self.target_location
				)
			)

	def on_cancel(self):
		self.set_book_location(self.source_location)
		self.db_set("status", TransferStatus.CANCELLED)

	def get_locked_book(self):
		"""Locked so the book cannot be issued or moved by someone else before this is saved."""
		return frappe.db.get_value(DocTypes.BOOK, self.book, ["status", "location"], as_dict=True, for_update=True)

	def set_book_location(self, location):
		value = None if is_same_location(location, UNASSIGNED) else location
		frappe.db.set_value(DocTypes.BOOK, self.book, "location", value)


def is_same_location(a, b):
	return a.casefold() == b.casefold()


@frappe.whitelist()
def get_source_location(book):
	"""Current location of the book, to show it on the form before the first save."""
	frappe.has_permission(DocTypes.BOOK, "read", doc=book, throw=True)
	return frappe.db.get_value(DocTypes.BOOK, book, "location") or UNASSIGNED

import frappe
from frappe import _
from frappe.model.document import Document

from library_management.constants import BookStatus, DocTypes, StockEntryType
from library_management.stock import apply_stock_change

# entry type -> (Book counter it moves, direction)
EFFECTS = {
	StockEntryType.PURCHASE: ("total_copies", 1),
	StockEntryType.DAMAGED: ("damaged_copies", 1),
	StockEntryType.LOST: ("lost_copies", 1),
	StockEntryType.FOUND: ("lost_copies", -1),
}


class LibraryStockEntry(Document):
	def validate(self):
		if self.quantity <= 0:
			frappe.throw(_("Quantity must be greater than zero."))

		if self.entry_type in (StockEntryType.DAMAGED, StockEntryType.LOST):
			# Locked so the book cannot be issued between this check and the stock update
			status = frappe.db.get_value(DocTypes.BOOK, self.book, "status", for_update=True)
			if status == BookStatus.ISSUED:
				frappe.throw(
					_("Book {0} is currently Issued. Return it before marking {1}.").format(self.book, self.entry_type)
				)

	def on_submit(self):
		self.move_stock(1)

	def on_cancel(self):
		self.move_stock(-1)

	def move_stock(self, sign):
		counter, direction = EFFECTS[self.entry_type]
		apply_stock_change(self.book, counter, sign * direction * self.quantity)

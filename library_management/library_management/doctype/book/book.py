from frappe.model.document import Document
from frappe.utils import cint

from library_management.constants import BookStatus


class Book(Document):
	def before_insert(self):
		# Counters and status follow from the opening stock, never from the client or a duplicated Book
		self.damaged_copies = self.lost_copies = 0
		self.average_rating = self.review_count = 0
		self.status = BookStatus.AVAILABLE if cint(self.total_copies) > 0 else BookStatus.UNAVAILABLE

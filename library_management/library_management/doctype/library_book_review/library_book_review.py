import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from library_management.constants import DocTypes, Tables

# What Frappe draws when a Rating field does not say how many stars it has
FRAPPE_DEFAULT_STARS = 5


class LibraryBookReview(Document):
	def validate(self):
		if flt(self.rating) <= 0:
			frappe.throw(_("Please give a rating of at least one star."))
		self.validate_one_review_per_member()

	def on_update(self):
		previous = self.get_doc_before_save()
		if previous and previous.book != self.book:
			update_book_rating(previous.book)
		update_book_rating(self.book)

	def after_delete(self):
		update_book_rating(self.book)

	def validate_one_review_per_member(self):
		# Lock the book so two simultaneous saves cannot both pass the duplicate check
		frappe.db.get_value(DocTypes.BOOK, self.book, "name", for_update=True)
		existing = frappe.db.get_value(
			self.doctype,
			{"book": self.book, "member": self.member, "name": ("!=", self.name)},
			for_update=True,
		)
		if existing:
			frappe.throw(_("Member {0} has already reviewed this book in {1}.").format(self.member, existing))


def get_max_stars():
	"""Star count of the rating field. Ratings are stored as a 0-1 fraction of it."""
	return cint(frappe.get_meta(DocTypes.BOOK_REVIEW).get_field("rating").options) or FRAPPE_DEFAULT_STARS


def update_book_rating(book):
	frappe.db.get_value(DocTypes.BOOK, book, "name", for_update=True)
	# Locking read: a plain SELECT can miss a review committed after this transaction's snapshot
	count, average = frappe.db.sql(
		f"select count(*), avg(rating) from {Tables.BOOK_REVIEW} where book = %s for update", book
	)[0]
	frappe.db.set_value(
		DocTypes.BOOK,
		book,
		{
			"review_count": count,
			"average_rating": flt(
				flt(average) * get_max_stars(), frappe.get_precision(DocTypes.BOOK, "average_rating")
			),
		},
	)

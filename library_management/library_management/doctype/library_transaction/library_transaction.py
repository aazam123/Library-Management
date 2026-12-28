import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import date_diff, flt, getdate

from library_management.constants import BookStatus, DocTypes, Tables, TxType
from library_management.fines import refresh_fine_status, refresh_member_outstanding
from library_management.holds import (
	check_hold,
	fulfil_hold,
	refresh_hold,
	reopen_hold,
	suspend_hold,
)


class LibraryTransaction(Document):
	def onload(self):
		self.set_onload("keep_on_cancel_all", [DocTypes.RESERVATION])

	def validate(self):
		if self.type not in (TxType.ISSUE, TxType.RETURN):
			frappe.throw(_("Transaction Type must be either {0} or {1}.").format(_(TxType.ISSUE), _(TxType.RETURN)))

		if not self.date:
			frappe.throw(_("Transaction Date is required."))

		self.validate_by_type()
		self.set_fine()

	def before_submit(self):
		# Re-check right before submit: another user may have changed the book since the draft was saved
		self.validate_by_type()
		self.set_fine()

	def on_submit(self):
		self.set_book_status(BookStatus.ISSUED if self.type == TxType.ISSUE else BookStatus.AVAILABLE)
		if self.type == TxType.ISSUE:
			fulfil_hold(self.book, self.member, self.name)
		else:
			# Not Applicable when there is no fine, otherwise Unpaid until a Library Fine Payment settles it
			self.fine_status = refresh_fine_status(self.name)
		refresh_hold(self.book)

	def before_cancel(self):
		# Cancelling a Return puts the copy back on loan, impossible once it was written off as damaged or lost
		if self.type == TxType.RETURN and self.get_book_status() == BookStatus.UNAVAILABLE:
			frappe.throw(_("Book {0} has no usable copy left. Cancel its Library Stock Entry first.").format(self.book))

	def on_cancel(self):
		# A reservation this Issue fulfilled is reopened below, so that link must not block the cancel
		self.ignore_linked_doctypes = (DocTypes.RESERVATION,)
		# Reverse the book status so cancelling never leaves stale data
		self.set_book_status(BookStatus.AVAILABLE if self.type == TxType.ISSUE else BookStatus.ISSUED)
		if self.type == TxType.ISSUE:
			reopen_hold(self.name)
		else:
			suspend_hold(self.book)
			refresh_member_outstanding(self.member)
		refresh_hold(self.book)

	def validate_by_type(self):
		if self.type == TxType.ISSUE:
			self.validate_issue()
		else:
			self.validate_return()

	def validate_issue(self):
		self.validate_membership()

		book_status = self.get_book_status()
		if book_status != BookStatus.AVAILABLE:
			frappe.throw(
				_("Book {0} is currently {1} and cannot be issued.").format(
					self.book, book_status or "unavailable"
				)
			)

		check_hold(self.book, self.member)

		max_books = frappe.db.get_single_value(DocTypes.SETTINGS, "max_books_allowed")
		if max_books and self.issued_count() >= max_books:
			frappe.throw(
				_("Member {0} has already reached the limit of {1} books.").format(self.member, max_books)
			)

	def validate_return(self):
		book_status = self.get_book_status()
		if book_status != BookStatus.ISSUED:
			frappe.throw(
				_("Book {0} is not currently issued (status: {1}).").format(
					self.book, book_status or "unknown"
				)
			)

		last_issue = frappe.db.get_value(
			DocTypes.TRANSACTION,
			{"book": self.book, "type": TxType.ISSUE, "docstatus": 1},
			["member", "date"],
			as_dict=True,
			order_by="date desc, creation desc",
		)
		if not last_issue:
			return
		if last_issue.member != self.member:
			frappe.throw(
				_("Book {0} was issued to {1}, not {2}.").format(self.book, last_issue.member, self.member)
			)
		if getdate(self.date) < getdate(last_issue.date):
			frappe.throw(_("Return date cannot be before the issue date ({0}).").format(last_issue.date))

	def validate_membership(self):
		tx_date = getdate(self.date)

		active_membership = frappe.db.exists(
			DocTypes.MEMBERSHIP,
			{
				"member": self.member,
				"docstatus": 1,
				"from_date": ("<=", tx_date),
				"to_date": (">=", tx_date),
			},
		)

		if not active_membership:
			frappe.throw(
				_("Member {0} does not have an active submitted membership on {1}.").format(
					self.member, tx_date
				)
			)

	def set_fine(self):
		"""Fine = days held beyond the loan period x fine per day; only Return transactions carry a fine."""
		self.fine_amount = 0
		if self.type != TxType.RETURN:
			return

		loan_period = frappe.db.get_single_value(DocTypes.SETTINGS, "loan_period") or 0
		fine_per_day = flt(frappe.db.get_single_value(DocTypes.SETTINGS, "fine_per_day"))
		if loan_period <= 0 or fine_per_day <= 0:
			return

		issue_date = frappe.db.get_value(
			DocTypes.TRANSACTION,
			{
				"book": self.book,
				"member": self.member,
				"type": TxType.ISSUE,
				"docstatus": 1,
				"date": ("<=", getdate(self.date)),
			},
			"date",
			order_by="date desc, creation desc",
		)
		if not issue_date:
			return

		extra_days = date_diff(getdate(self.date), getdate(issue_date)) - loan_period
		self.fine_amount = flt(max(0, extra_days) * fine_per_day)

	def get_book_status(self):
		return frappe.db.get_value(DocTypes.BOOK, self.book, "status", for_update=True)

	def issued_count(self):
		"""Books currently held by the member: submitted issues minus submitted returns."""
		counts = dict(
			frappe.db.sql(
				f"""select type, count(*) from {Tables.TRANSACTION}
				where member=%s and docstatus=1 group by type""",
				self.member,
			)
		)
		return counts.get(TxType.ISSUE, 0) - counts.get(TxType.RETURN, 0)

	def set_book_status(self, status):
		frappe.db.set_value(DocTypes.BOOK, self.book, "status", status)


@frappe.whitelist()
def get_book_status_by_type():
	"""Status a book must have for each transaction type; used by the form's book filter."""
	return {TxType.ISSUE: BookStatus.AVAILABLE, TxType.RETURN: BookStatus.ISSUED}

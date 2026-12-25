import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, getdate, nowdate

from library_management.constants import DocTypes, FineStatus, TxType
from library_management.fines import get_settled
from library_management.loans import get_open_issues

sitemap = 0


def get_context(context):
	"""The logged-in member's own loans and unpaid fines. The member comes from the session, never the URL."""
	context.no_cache = 1
	context.title = _("My Library")
	context.is_guest = frappe.session.user == "Guest"
	context.member = None
	if context.is_guest:
		return

	context.member = frappe.db.get_value(
		DocTypes.MEMBER, {"email": frappe.session.user}, ["name", "full_name"], as_dict=True
	)
	if not context.member:
		return

	context.issued_books = get_issued_books(context.member.name)
	context.unpaid_fines = get_unpaid_fines(context.member.name)
	add_book_titles(context.issued_books + context.unpaid_fines)
	context.total_due = sum(fine.due for fine in context.unpaid_fines)


def get_issued_books(member):
	today = getdate(nowdate())
	loan_period = cint(frappe.db.get_single_value(DocTypes.SETTINGS, "loan_period"))
	books = get_open_issues(today, member)
	for row in books:
		# No loan period configured: there is no due date and nothing is overdue, as in the report
		row.due_date = add_days(row.tx_date, loan_period) if loan_period > 0 else None
		row.overdue_days = max(0, date_diff(today, row.due_date)) if row.due_date else 0
	return books


def get_unpaid_fines(member):
	fines = frappe.get_all(
		DocTypes.TRANSACTION,
		filters={
			"docstatus": 1,
			"member": member,
			"type": TxType.RETURN,
			"fine_status": ("in", (FineStatus.UNPAID, FineStatus.PARTIALLY_PAID)),
		},
		fields=["name", "book", "date", "fine_amount", "fine_status"],
		order_by="date desc, creation desc",
	)
	for row in fines:
		row.paid, row.waived = get_settled(row.name)
		row.due = row.fine_amount - row.paid - row.waived
	return fines


def add_book_titles(rows):
	titles = dict(
		frappe.get_all(
			DocTypes.BOOK,
			filters={"name": ("in", {row.book for row in rows})},
			fields=["name", "title"],
			as_list=True,
		)
	)
	for row in rows:
		row.title = titles.get(row.book)

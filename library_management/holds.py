"""FIFO hold queue of a book, built from submitted Library Reservations with status Reserved.

A hold's pickup window (expiry_date) starts only while the book is on the shelf, so a member waiting
for an issued book never loses their turn. A lapsed window is skipped at once, whether or not the
daily job has marked it Expired yet.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, formatdate, getdate, nowdate

from library_management.constants import BookStatus, DocTypes, ReservationStatus


def get_queue(book):
	"""Open reservations of the book, first come first served."""
	return frappe.get_all(
		DocTypes.RESERVATION,
		filters={"book": book, "docstatus": 1, "status": ReservationStatus.RESERVED},
		fields=["name", "member", "expiry_date"],
		order_by="reservation_date asc, creation asc",
	)


def is_lapsed(hold):
	return bool(hold.expiry_date) and getdate(hold.expiry_date) < getdate(nowdate())


def check_hold(book, member):
	"""Stop an Issue to anyone but the member whose turn it is. Judged by today, not the Issue's date."""
	hold = next((h for h in get_queue(book) if not is_lapsed(h)), None)
	if hold and hold.member != member:
		until = _(" until {0}").format(formatdate(hold.expiry_date)) if hold.expiry_date else ""
		frappe.throw(_("Book {0} is reserved for {1}{2}.").format(book, hold.member, until))


def refresh_hold(book):
	"""Expire lapsed holds, start the window of the next one if the book is free, mirror it on the Book."""
	status = frappe.db.get_value(DocTypes.BOOK, book, "status", for_update=True)
	head = None
	for hold in get_queue(book):
		if is_lapsed(hold):
			frappe.db.set_value(DocTypes.RESERVATION, hold.name, "status", ReservationStatus.EXPIRED)
		else:
			head = hold
			break

	if head and status == BookStatus.AVAILABLE and not head.expiry_date:
		days = cint(frappe.db.get_single_value(DocTypes.SETTINGS, "hold_days"))
		head.expiry_date = add_days(nowdate(), days)
		frappe.db.set_value(DocTypes.RESERVATION, head.name, "expiry_date", head.expiry_date)
		queue_hold_email(head)

	frappe.db.set_value(
		DocTypes.BOOK,
		book,
		{
			"reserved_for": head.member if head else None,
			"reservation_expiry": head.expiry_date if head else None,
		},
	)


def fulfil_hold(book, member, transaction):
	"""The member got the book: close their reservation and remember which Issue did it."""
	for hold in get_queue(book):
		if hold.member == member:
			frappe.db.set_value(
				DocTypes.RESERVATION,
				hold.name,
				{"status": ReservationStatus.FULFILLED, "fulfilled_by": transaction},
			)


def reopen_hold(transaction):
	"""The Issue was cancelled: the reservation it fulfilled goes back into the queue."""
	for name in frappe.get_all(DocTypes.RESERVATION, filters={"fulfilled_by": transaction, "docstatus": 1}, pluck="name"):
		frappe.db.set_value(
			DocTypes.RESERVATION,
			name,
			{"status": ReservationStatus.RESERVED, "fulfilled_by": None, "expiry_date": None},
		)


def suspend_hold(book):
	"""The book left the shelf again (a Return was cancelled): stop any running pickup window."""
	for hold in get_queue(book):
		if hold.expiry_date and not is_lapsed(hold):
			frappe.db.set_value(DocTypes.RESERVATION, hold.name, "expiry_date", None)


def queue_hold_email(hold):
	"""Tell the member their book is ready, after commit so a mail problem never blocks the Return."""
	if not frappe.db.get_single_value(DocTypes.SETTINGS, "send_hold_notifications"):
		return
	if not frappe.db.get_value(DocTypes.MEMBER, hold.member, "email"):
		return
	frappe.enqueue(send_hold_email, queue="short", enqueue_after_commit=True, reservation=hold.name)


def send_hold_email(reservation):
	doc = frappe.get_doc(DocTypes.RESERVATION, reservation)
	if doc.status != ReservationStatus.RESERVED or not doc.expiry_date:
		# fulfilled, cancelled or suspended before the job ran
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	full_name, email = frappe.db.get_value(DocTypes.MEMBER, doc.member, ["full_name", "email"])
	frappe.sendmail(
		recipients=[email],
		subject=settings.hold_subject,
		template="hold_ready",
		args={
			"full_name": full_name,
			"message": settings.hold_message,
			"book_title": frappe.db.get_value(DocTypes.BOOK, doc.book, "title"),
			"expiry_date": formatdate(doc.expiry_date),
			"library_name": settings.library_name,
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)

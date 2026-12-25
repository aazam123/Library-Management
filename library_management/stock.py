"""Copy counts of a Book, moved only by submitting or cancelling a Library Stock Entry.

Invariant: total - damaged - lost >= copies out on loan, and no counter is negative. The same check
covers submit and cancel, so an entry cannot be cancelled once later events depend on it.
"""

import frappe
from frappe import _

from library_management.constants import BookStatus, DocTypes
from library_management.holds import refresh_hold, suspend_hold


def apply_stock_change(book, counter, delta):
	# Locked so an Issue or a second Stock Entry cannot use the same copy in between
	row = frappe.db.get_value(
		DocTypes.BOOK, book, ["status", "total_copies", "damaged_copies", "lost_copies"], as_dict=True, for_update=True
	)
	row[counter] += delta

	on_loan = 1 if row.status == BookStatus.ISSUED else 0
	usable = row.total_copies - row.damaged_copies - row.lost_copies
	if min(row.total_copies, row.damaged_copies, row.lost_copies) < 0 or usable < on_loan:
		frappe.throw(
			_("Not possible for {0}: it would leave total {1}, damaged {2}, lost {3}, on loan {4}.").format(
				book, row.total_copies, row.damaged_copies, row.lost_copies, on_loan
			)
		)

	status = row.status
	if not on_loan:
		status = BookStatus.AVAILABLE if usable else BookStatus.UNAVAILABLE
	frappe.db.set_value(DocTypes.BOOK, book, {counter: row[counter], "status": status})

	if status == BookStatus.UNAVAILABLE:
		# no copy to collect: stop a running pickup window, the member keeps their place
		suspend_hold(book)
	refresh_hold(book)

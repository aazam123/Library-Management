"""Names the code refers to by identifier instead of repeating the string.

Each class below mirrors the options of a DocType Select field (see OPTION_SOURCES) or the report
config. setup.verify_constants runs on every migrate and fails if they drift apart, so a changed
option can never silently break the code.
"""

ADMIN_ROLE = "System Manager"
LIBRARIAN_ROLE = "Librarian"
MODULE = "library_management"
REPORT_NAME = "Overdue Books and Fines"


class DocTypes:
	BOOK = "Book"
	MEMBER = "Library Member"
	MEMBERSHIP = "Library Membership"
	TRANSACTION = "Library Transaction"
	FINE_PAYMENT = "Library Fine Payment"
	SETTINGS = "Library Settings"


class Tables:
	"""Quoted SQL table names, derived from DocTypes so a DocType is only ever named once."""

	BOOK = f"`tab{DocTypes.BOOK}`"
	MEMBER = f"`tab{DocTypes.MEMBER}`"
	MEMBERSHIP = f"`tab{DocTypes.MEMBERSHIP}`"
	TRANSACTION = f"`tab{DocTypes.TRANSACTION}`"
	FINE_PAYMENT = f"`tab{DocTypes.FINE_PAYMENT}`"


class TxType:
	ISSUE = "Issue"
	RETURN = "Return"


class BookStatus:
	AVAILABLE = "Available"
	ISSUED = "Issued"


class FineStatus:
	NOT_APPLICABLE = "Not Applicable"
	UNPAID = "Unpaid"
	PARTIALLY_PAID = "Partially Paid"
	PAID = "Paid"
	WAIVED = "Waived"


class ReportRow:
	OVERDUE_BOOK = "Overdue Book"
	UNPAID_FINE = "Unpaid Fine"
	COLLECTED_FINE = "Collected Fine"
	OVERDUE = "Overdue"


class ReportMode:
	ALL = "All"
	OVERDUE = "Overdue"
	UNPAID_FINES = "Unpaid Fines"
	COLLECTED_FINES = "Collected Fines"


# class -> (DocType, fieldname) whose Select options the class must match exactly
OPTION_SOURCES = {
	TxType: (DocTypes.TRANSACTION, "type"),
	BookStatus: (DocTypes.BOOK, "status"),
	FineStatus: (DocTypes.TRANSACTION, "fine_status"),
}

"""Names the code refers to by identifier instead of repeating the string.

Each class below mirrors the options of a DocType Select field (see OPTION_SOURCES) or the report
config. setup.verify_constants runs on every migrate and fails if they drift apart, so a changed
option can never silently break the code.
"""

ADMIN_ROLE = "System Manager"
LIBRARIAN_ROLE = "Librarian"
MODULE = "library_management"
APP_TITLE = "Library Management"

# Source of a Library Book Transfer whose book has no location yet; the Book itself keeps an empty one
UNASSIGNED_LOCATION = "Unassigned"


class Reports:
	OVERDUE = "Overdue Books and Fines"
	STOCK_BALANCE = "Book Stock Balance"
	BOOK_REQUESTS = "Library Book Requests Summary"
	MIS = "Library MIS Report"


class Workspaces:
	"""The pages that have their own section in the MIS report."""

	LIBRARY = "Library"
	MANAGEMENT = "Library Management"
	RESERVATIONS = "Library Reservations"
	BOOK_REVIEWS = "Library Book Reviews"
	NOTICES = "Library Notices"
	MEMBERSHIP_RENEWALS = "Library Membership Renewals"
	FINE_WAIVERS = "Library Fine Waivers"
	BOOK_TRANSFERS = "Library Book Transfers"
	DAMAGE_CHARGES = "Library Damage Charges"
	READING_LOGS = "Library Reading Logs"


class DocTypes:
	BOOK = "Book"
	MEMBER = "Library Member"
	MEMBERSHIP = "Library Membership"
	TRANSACTION = "Library Transaction"
	FINE_PAYMENT = "Library Fine Payment"
	FINE_WAIVER = "Library Fine Waiver"
	SETTINGS = "Library Settings"
	RESERVATION = "Library Reservation"
	STOCK_ENTRY = "Library Stock Entry"
	DAMAGE_CHARGE = "Library Damage Charge"
	BOOK_TRANSFER = "Library Book Transfer"
	BOOK_REQUEST = "Library Book Request"
	BOOK_REVIEW = "Library Book Review"
	NOTICE = "Library Notice"
	MEMBERSHIP_RENEWAL = "Library Membership Renewal"
	READING_LOG = "Library Reading Log"


class Tables:
	"""Quoted SQL table names, derived from DocTypes so a DocType is only ever named once."""

	BOOK = f"`tab{DocTypes.BOOK}`"
	MEMBER = f"`tab{DocTypes.MEMBER}`"
	MEMBERSHIP = f"`tab{DocTypes.MEMBERSHIP}`"
	TRANSACTION = f"`tab{DocTypes.TRANSACTION}`"
	FINE_PAYMENT = f"`tab{DocTypes.FINE_PAYMENT}`"
	FINE_WAIVER = f"`tab{DocTypes.FINE_WAIVER}`"
	DAMAGE_CHARGE = f"`tab{DocTypes.DAMAGE_CHARGE}`"
	RESERVATION = f"`tab{DocTypes.RESERVATION}`"
	BOOK_REVIEW = f"`tab{DocTypes.BOOK_REVIEW}`"


class TxType:
	ISSUE = "Issue"
	RETURN = "Return"


class BookStatus:
	AVAILABLE = "Available"
	ISSUED = "Issued"
	UNAVAILABLE = "Unavailable"


class FineStatus:
	NOT_APPLICABLE = "Not Applicable"
	UNPAID = "Unpaid"
	PARTIALLY_PAID = "Partially Paid"
	PAID = "Paid"
	WAIVED = "Waived"


class WaiverStatus:
	DRAFT = "Draft"
	APPROVED = "Approved"
	CANCELLED = "Cancelled"


class ReservationStatus:
	RESERVED = "Reserved"
	FULFILLED = "Fulfilled"
	EXPIRED = "Expired"
	CANCELLED = "Cancelled"


class RenewalStatus:
	DRAFT = "Draft"
	RENEWED = "Renewed"
	CANCELLED = "Cancelled"


class TransferStatus:
	DRAFT = "Draft"
	TRANSFERRED = "Transferred"
	CANCELLED = "Cancelled"


class StockEntryType:
	PURCHASE = "Purchase"
	DAMAGED = "Damaged"
	LOST = "Lost"
	FOUND = "Found"


class DamageType:
	"""The Stock Entry types a member can be charged for."""

	DAMAGED = StockEntryType.DAMAGED
	LOST = StockEntryType.LOST


class ChargeStatus:
	DRAFT = "Draft"
	CHARGED = "Charged"
	CANCELLED = "Cancelled"


class ReadingLogStatus:
	CHECKED_IN = "Checked In"
	CHECKED_OUT = "Checked Out"


class BookRequestStatus:
	PENDING = "Pending"
	APPROVED = "Approved"
	ORDERED = "Ordered"
	RECEIVED = "Received"
	REJECTED = "Rejected"


# Requests the library still has to act on
OPEN_REQUEST_STATUSES = (BookRequestStatus.PENDING, BookRequestStatus.APPROVED, BookRequestStatus.ORDERED)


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
	ReservationStatus: (DocTypes.RESERVATION, "status"),
	StockEntryType: (DocTypes.STOCK_ENTRY, "entry_type"),
	BookRequestStatus: (DocTypes.BOOK_REQUEST, "status"),
	RenewalStatus: (DocTypes.MEMBERSHIP_RENEWAL, "status"),
	WaiverStatus: (DocTypes.FINE_WAIVER, "status"),
	TransferStatus: (DocTypes.BOOK_TRANSFER, "status"),
	DamageType: (DocTypes.DAMAGE_CHARGE, "damage_type"),
	ChargeStatus: (DocTypes.DAMAGE_CHARGE, "status"),
	ReadingLogStatus: (DocTypes.READING_LOG, "status"),
}

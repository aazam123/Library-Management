import frappe
from frappe import _
from frappe.utils import cint, getdate, nowdate

from library_management.constants import BookStatus, DocTypes
from library_management.library_management.doctype.library_notice.library_notice import get_published_notices

BADGES = {BookStatus.AVAILABLE: "success", BookStatus.ISSUED: "warning"}
SEARCH_FIELDS = ("title", "author", "isbn")


def get_context(context):
	"""Public catalogue: only the columns listed here ever reach the page."""
	context.no_cache = 1
	context.title = _("Library Catalog")
	context.notices = get_published_notices()
	context.search_query = query = (frappe.form_dict.get("q") or "").strip()
	page_size = cint(frappe.db.get_single_value(DocTypes.SETTINGS, "portal_page_size"))

	books = frappe.get_all(
		DocTypes.BOOK,
		or_filters=[[field, "like", f"%{query}%"] for field in SEARCH_FIELDS] if query else None,
		fields=["name", "title", "author", "isbn", "status", "reserved_for", "reservation_expiry"],
		order_by="title asc",
		# one extra row tells whether the list was cut off
		limit=page_size + 1,
	)
	context.truncated = len(books) > page_size
	context.books = books[:page_size]

	today = getdate(nowdate())
	for book in context.books:
		held = (
			book.status == BookStatus.AVAILABLE
			and book.reserved_for
			and (not book.reservation_expiry or getdate(book.reservation_expiry) >= today)
		)
		# a book on hold is on the shelf but cannot be borrowed by others; never show who holds it
		book.label = _("Reserved") if held else _(book.status)
		book.badge = "info" if held else BADGES.get(book.status, "secondary")

	context.is_guest = frappe.session.user == "Guest"
	if not context.is_guest:
		# Frappe checks CSRF only once the session has a token, and only Desk creates one;
		# without this a portal-only member's POSTs would be accepted from any site
		frappe.sessions.get_csrf_token()
	context.member = None if context.is_guest else frappe.db.get_value(DocTypes.MEMBER, {"email": frappe.session.user})

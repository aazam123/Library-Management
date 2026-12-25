import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint

from library_management.constants import DocTypes


def requests_per_hour():
	return cint(frappe.db.get_single_value(DocTypes.SETTINGS, "portal_requests_per_hour"))


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=requests_per_hour, seconds=60 * 60, user_based=True)
def submit_book_request(book_title: str, author: str = "", isbn: str = "", remarks: str = ""):
	"""Portal request by the member linked to the logged-in user. The member is never taken from the client."""
	member = frappe.db.get_value(DocTypes.MEMBER, {"email": frappe.session.user})
	if not member:
		frappe.throw(_("No Library Member profile is linked to your account."), frappe.PermissionError)

	if not book_title.strip():
		frappe.throw(_("Book Title is required."))

	# status, date and quantity come from the DocType defaults; duplicates are refused by its validate()
	doc = frappe.get_doc(
		{
			"doctype": DocTypes.BOOK_REQUEST,
			"requested_by": member,
			"book_title": book_title.strip(),
			"author": author.strip(),
			"isbn": isbn.strip(),
			"remarks": remarks.strip(),
		}
	).insert(ignore_permissions=True)
	return {"name": doc.name, "message": _("Request {0} submitted.").format(doc.name)}

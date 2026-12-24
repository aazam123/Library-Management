import frappe

from library_management.constants import ADMIN_ROLE, LIBRARIAN_ROLE


def has_app_permission():
	"""Show the app on the Apps screen only to users who can actually use it."""
	return bool({ADMIN_ROLE, LIBRARIAN_ROLE} & set(frappe.get_roles()))

import frappe
from frappe.model.utils.rename_field import rename_field


def execute():
	"""Library Fine Payment v1 (one full payment per fine) -> v2 (paid + waived, status tracking)."""
	doctype = "Library Fine Payment"
	if not frappe.db.has_column(doctype, "transaction"):
		return

	rename_field(doctype, "transaction", "library_transaction")
	rename_field(doctype, "mode_of_payment", "payment_mode")
	# v1 'amount' was the whole fine; it becomes the paid amount of the new model
	rename_field(doctype, "amount", "paid_amount")
	frappe.db.sql("UPDATE `tabLibrary Fine Payment` SET fine_amount = paid_amount, waived_amount = 0")

	from library_management.fines import refresh_fine_status

	for tx in frappe.get_all(
		"Library Transaction", filters={"type": "Return", "docstatus": 1}, pluck="name"
	):
		refresh_fine_status(tx)

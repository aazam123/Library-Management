import frappe
from frappe.utils import flt

from library_management.constants import DocTypes, FineStatus, Tables, TxType


def get_settled(transaction, exclude=None):
	"""(paid, waived) summed over submitted Library Fine Payments of a Return transaction."""
	conditions = "docstatus = 1 AND library_transaction = %(tx)s"
	if exclude:
		conditions += " AND name != %(exclude)s"
	paid, waived = frappe.db.sql(
		f"""SELECT IFNULL(SUM(paid_amount), 0), IFNULL(SUM(waived_amount), 0)
		FROM {Tables.FINE_PAYMENT} WHERE {conditions}""",
		{"tx": transaction, "exclude": exclude},
	)[0]
	return flt(paid), flt(waived)


def get_fine_status(fine, paid, waived):
	settled = flt(paid + waived, 2)
	fine = flt(fine, 2)
	if fine <= 0:
		return FineStatus.NOT_APPLICABLE
	if settled >= fine:
		return FineStatus.WAIVED if paid == 0 and waived > 0 else FineStatus.PAID
	return FineStatus.PARTIALLY_PAID if settled > 0 else FineStatus.UNPAID


def refresh_fine_status(transaction):
	"""Recompute paid_amount / fine_status on a submitted Return and the member's outstanding fine."""
	fine, member = frappe.db.get_value(DocTypes.TRANSACTION, transaction, ["fine_amount", "member"])
	paid, waived = get_settled(transaction)
	status = get_fine_status(fine, paid, waived)

	frappe.db.set_value(
		DocTypes.TRANSACTION,
		transaction,
		{"paid_amount": paid, "fine_status": status},
		update_modified=False,
	)
	refresh_member_outstanding(member)
	return status


def refresh_member_outstanding(member):
	"""Outstanding = fines charged on the member's submitted Returns minus everything paid or waived."""
	charged = frappe.db.sql(
		f"""SELECT IFNULL(SUM(fine_amount), 0) FROM {Tables.TRANSACTION}
		WHERE member = %s AND type = %s AND docstatus = 1""",
		(member, TxType.RETURN),
	)[0][0]
	settled = frappe.db.sql(
		f"""SELECT IFNULL(SUM(paid_amount + waived_amount), 0) FROM {Tables.FINE_PAYMENT}
		WHERE member = %s AND docstatus = 1""",
		member,
	)[0][0]
	frappe.db.set_value(
		DocTypes.MEMBER, member, "outstanding_fine", max(0.0, flt(charged) - flt(settled)), update_modified=False
	)

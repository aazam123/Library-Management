import frappe
from frappe import _
from frappe.utils import flt, getdate

from library_management.constants import DocTypes, FineStatus, Tables, TxType

# Everything that settles a fine: submitted payments (which may waive a part) and submitted waivers
SETTLEMENTS = f"""(
	SELECT library_transaction, member, payment_date AS settled_on, paid_amount, waived_amount
	FROM {Tables.FINE_PAYMENT} WHERE docstatus = 1
	UNION ALL
	SELECT `transaction`, library_member, waiver_date, 0, waived_amount
	FROM {Tables.FINE_WAIVER} WHERE docstatus = 1
)"""


def get_settled(transaction, exclude=None, lock=False):
	"""(paid, waived) over submitted Library Fine Payments and Library Fine Waivers of a Return.

	lock=True reads the latest committed rows instead of the snapshot this database transaction
	started with, so a settlement submitted a moment ago by another user is counted.
	"""
	values = {"tx": transaction, "exclude": exclude or ""}
	for_update = "FOR UPDATE" if lock else ""
	paid, waived = frappe.db.sql(
		f"""SELECT IFNULL(SUM(paid_amount), 0), IFNULL(SUM(waived_amount), 0) FROM {Tables.FINE_PAYMENT}
		WHERE docstatus = 1 AND library_transaction = %(tx)s AND name != %(exclude)s {for_update}""",
		values,
	)[0]
	waiver = frappe.db.sql(
		f"""SELECT IFNULL(SUM(waived_amount), 0) FROM {Tables.FINE_WAIVER}
		WHERE docstatus = 1 AND `transaction` = %(tx)s AND name != %(exclude)s {for_update}""",
		values,
	)[0][0]
	return flt(paid), flt(waived) + flt(waiver)


def check_settlement(doc, transaction, member, date, amount, lock=False):
	"""Validate a payment or waiver of `amount` against the Return it settles; returns that Return.

	Payments and waivers share this check, so together they can never exceed the fine. Pass lock=True
	when submitting: it makes simultaneous submits for the same fine wait for each other.
	"""
	tx = frappe.db.get_value(
		DocTypes.TRANSACTION,
		transaction,
		["docstatus", "type", "member", "date", "fine_amount"],
		as_dict=True,
		for_update=lock,
	)
	if not tx:
		frappe.throw(_("Transaction {0} does not exist.").format(transaction))
	if tx.docstatus != 1 or tx.type != TxType.RETURN:
		frappe.throw(_("{0} can only be linked to a submitted Return transaction.").format(_(doc.doctype)))
	if flt(tx.fine_amount) <= 0:
		frappe.throw(_("Transaction {0} has no fine.").format(transaction))
	if member and member != tx.member:
		frappe.throw(_("Member does not match the selected Library Transaction."))
	if getdate(date) < getdate(tx.date):
		frappe.throw(_("Date cannot be before the return date ({0}).").format(tx.date))

	settled = flt(sum(get_settled(transaction, exclude=doc.name, lock=lock)), 2)
	total = flt(settled + flt(amount), 2)
	if total > flt(tx.fine_amount, 2):
		frappe.throw(
			_("Total settled amount ({0}) cannot exceed the fine amount ({1}). Already settled: {2}.").format(
				total, flt(tx.fine_amount, 2), settled
			)
		)
	return tx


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
	fine, member = frappe.db.get_value(
		DocTypes.TRANSACTION, transaction, ["fine_amount", "member"], for_update=True
	)
	paid, waived = get_settled(transaction, lock=True)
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
	"""Outstanding = overdue fines on submitted Returns, minus everything paid or waived, plus damage charges."""
	charged = frappe.db.sql(
		f"""SELECT IFNULL(SUM(fine_amount), 0) FROM {Tables.TRANSACTION}
		WHERE member = %s AND type = %s AND docstatus = 1""",
		(member, TxType.RETURN),
	)[0][0]
	settled = frappe.db.sql(
		f"SELECT IFNULL(SUM(paid_amount + waived_amount), 0) FROM {SETTLEMENTS} s WHERE member = %s",
		member,
	)[0][0]
	damages = frappe.db.sql(
		f"""SELECT IFNULL(SUM(charge_amount), 0) FROM {Tables.DAMAGE_CHARGE}
		WHERE library_member = %s AND docstatus = 1""",
		member,
	)[0][0]
	outstanding = max(0.0, flt(charged) - flt(settled)) + flt(damages)
	frappe.db.set_value(DocTypes.MEMBER, member, "outstanding_fine", outstanding, update_modified=False)

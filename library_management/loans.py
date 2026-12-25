import frappe

from library_management.constants import Tables, TxType


def get_open_issues(as_on_date, member=None):
	"""Submitted Issues whose book was still out on as_on_date, oldest first.

	An Issue is open if no later submitted Return exists for the same book. "Later" is decided by date,
	then creation, so a same-day Issue -> Return -> Issue sequence resolves correctly.
	"""
	member_condition = "AND t.member = %(member)s" if member else ""
	return frappe.db.sql(
		f"""
		SELECT t.name AS transaction, t.book, t.member, t.date AS tx_date
		FROM {Tables.TRANSACTION} t
		WHERE t.docstatus = 1
			AND t.type = %(issue_type)s
			AND t.date <= %(as_on_date)s
			{member_condition}
			AND NOT EXISTS (
				SELECT 1 FROM {Tables.TRANSACTION} r
				WHERE r.docstatus = 1
					AND r.type = %(return_type)s
					AND r.book = t.book
					AND r.date <= %(as_on_date)s
					AND (r.date > t.date OR (r.date = t.date AND r.creation > t.creation))
			)
		ORDER BY t.date ASC, t.creation ASC
		""",
		{
			"as_on_date": as_on_date,
			"member": member,
			"issue_type": TxType.ISSUE,
			"return_type": TxType.RETURN,
		},
		as_dict=True,
	)

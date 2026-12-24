import frappe
from frappe.utils import flt, getdate, nowdate

from library_management.constants import REPORT_NAME, ReportMode, Tables, TxType
from library_management.library_management.report.overdue_books_and_fines.overdue_books_and_fines import (
	get_overdue_rows,
)


def _report_route(mode):
	"""Where clicking a custom card goes: the report, pre-set to the matching mode."""
	return {"route": ["query-report", REPORT_NAME], "route_options": {"report_mode": mode}}


@frappe.whitelist()
def get_unpaid_fines():
	"""Number Card (Custom): fine still to collect, i.e. charged on submitted Returns minus paid and waived."""
	total = frappe.db.sql(
		f"""
		SELECT IFNULL(SUM(t.fine_amount - IFNULL(s.settled, 0)), 0)
		FROM {Tables.TRANSACTION} t
		LEFT JOIN (
			SELECT library_transaction, SUM(paid_amount + waived_amount) AS settled
			FROM {Tables.FINE_PAYMENT} WHERE docstatus = 1 GROUP BY library_transaction
		) s ON s.library_transaction = t.name
		WHERE t.docstatus = 1 AND t.type = %s AND t.fine_amount > 0
		""",
		TxType.RETURN,
	)[0][0]
	return {"value": max(0.0, flt(total)), "fieldtype": "Currency", **_report_route(ReportMode.UNPAID_FINES)}


@frappe.whitelist()
def get_overdue_books():
	"""Number Card (Custom): books currently out past the loan period; same rule as the report and reminders."""
	rows = get_overdue_rows(frappe._dict(), getdate(nowdate()))
	return {"value": len(rows), "fieldtype": "Int", **_report_route(ReportMode.OVERDUE)}

import frappe
from frappe.utils import add_days, cint, flt, getdate, nowdate

from library_management.constants import DocTypes, ReportMode, Reports, Tables, TxType
from library_management.fines import SETTLEMENTS
from library_management.library_management.doctype.library_book_review.library_book_review import get_max_stars
from library_management.library_management.report.overdue_books_and_fines.overdue_books_and_fines import (
	get_overdue_rows,
)


def _report_route(mode):
	"""Where clicking a custom card goes: the report, pre-set to the matching mode."""
	return {"route": ["query-report", Reports.OVERDUE], "route_options": {"report_mode": mode}}


@frappe.whitelist()
def get_unpaid_fines():
	"""Number Card (Custom): fine still to collect, i.e. charged on submitted Returns minus paid and waived."""
	frappe.has_permission(DocTypes.TRANSACTION, throw=True)
	total = frappe.db.sql(
		f"""
		SELECT IFNULL(SUM(t.fine_amount - IFNULL(s.settled, 0)), 0)
		FROM {Tables.TRANSACTION} t
		LEFT JOIN (
			SELECT library_transaction, SUM(paid_amount + waived_amount) AS settled
			FROM {SETTLEMENTS} x GROUP BY library_transaction
		) s ON s.library_transaction = t.name
		WHERE t.docstatus = 1 AND t.type = %s AND t.fine_amount > 0
		""",
		TxType.RETURN,
	)[0][0]
	return {"value": max(0.0, flt(total)), "fieldtype": "Currency", **_report_route(ReportMode.UNPAID_FINES)}


@frappe.whitelist()
def get_waived_fines():
	"""Number Card (Custom): fine forgiven, through Library Fine Waivers and within Library Fine Payments."""
	frappe.has_permission(DocTypes.TRANSACTION, throw=True)
	total = frappe.db.sql(f"SELECT IFNULL(SUM(waived_amount), 0) FROM {SETTLEMENTS} s")[0][0]
	return {"value": flt(total), "fieldtype": "Currency", "route": ["List", DocTypes.FINE_WAIVER]}


@frappe.whitelist()
def get_overdue_books():
	"""Number Card (Custom): books currently out past the loan period; same rule as the report and reminders."""
	frappe.has_permission(DocTypes.TRANSACTION, throw=True)
	rows = get_overdue_rows(frappe._dict(), getdate(nowdate()))
	return {"value": len(rows), "fieldtype": "Int", **_report_route(ReportMode.OVERDUE)}


@frappe.whitelist()
def get_average_rating():
	"""Number Card (Custom): mean of all reviews, in stars."""
	frappe.has_permission(DocTypes.BOOK_REVIEW, throw=True)
	average = frappe.db.sql(f"SELECT AVG(rating) FROM {Tables.BOOK_REVIEW}")[0][0]
	return {
		"value": flt(flt(average) * get_max_stars(), 1),
		"fieldtype": "Float",
		"precision": 1,
		"route": ["List", DocTypes.BOOK_REVIEW],
	}


@frappe.whitelist()
def get_memberships_due_for_renewal():
	"""Number Card (Custom): members whose last membership has ended or ends within the configured days."""
	frappe.has_permission(DocTypes.MEMBERSHIP, throw=True)
	days = cint(frappe.db.get_single_value(DocTypes.SETTINGS, "renewal_due_days"))
	due = frappe.db.sql_list(
		f"""
		SELECT m.name
		FROM {Tables.MEMBERSHIP} m
		WHERE m.docstatus = 1 AND m.to_date <= %s
			AND NOT EXISTS (
				SELECT 1 FROM {Tables.MEMBERSHIP} later
				WHERE later.member = m.member AND later.docstatus = 1 AND later.to_date > m.to_date
			)
		""",
		add_days(nowdate(), days),
	)
	card = {"value": len(due), "fieldtype": "Int"}
	if due:
		card.update(route=["List", DocTypes.MEMBERSHIP], route_options={"name": ["in", due]})
	return card


@frappe.whitelist()
def get_reviewed_books():
	"""Number Card (Custom): books having at least one review."""
	frappe.has_permission(DocTypes.BOOK_REVIEW, throw=True)
	return {
		"value": frappe.db.count(DocTypes.BOOK, {"review_count": (">", 0)}),
		"fieldtype": "Int",
		"route": ["List", DocTypes.BOOK],
		"route_options": {"review_count": [">", 0]},
	}

import json
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import date_diff, flt, formatdate, getdate, nowdate

from library_management.constants import DocTypes, FineStatus, ReportMode, ReportRow, Tables, TxType


def execute(filters=None):
	filters = frappe._dict(filters or {})
	as_on_date = getdate(filters.get("as_on_date") or nowdate())
	report_mode = filters.get("report_mode") or ReportMode.ALL

	data = []
	if report_mode in (ReportMode.ALL, ReportMode.OVERDUE):
		data.extend(get_overdue_rows(filters, as_on_date))
	if report_mode in (ReportMode.ALL, ReportMode.UNPAID_FINES):
		data.extend(get_unpaid_fine_rows(filters, as_on_date))
	if report_mode in (ReportMode.ALL, ReportMode.COLLECTED_FINES):
		data.extend(get_collected_fine_rows(filters, as_on_date))

	return get_columns(), data, None, get_chart_data(data), get_summary(data)


def get_columns():
	return [
		{"fieldname": "record_type", "label": _("Category"), "fieldtype": "Data", "width": 130},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{
			"fieldname": "transaction",
			"label": _("Transaction / Payment"),
			"fieldtype": "Dynamic Link",
			"options": "doc_type",
			"width": 170,
		},
		{"fieldname": "doc_type", "label": _("Document Type"), "fieldtype": "Data", "hidden": 1},
		{"fieldname": "book", "label": _("Book"), "fieldtype": "Link", "options": DocTypes.BOOK, "width": 150},
		{
			"fieldname": "member",
			"label": _("Member"),
			"fieldtype": "Link",
			"options": DocTypes.MEMBER,
			"width": 150,
		},
		{"fieldname": "tx_date", "label": _("Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "days_info", "label": _("Days Overdue"), "fieldtype": "Int", "width": 120},
		{"fieldname": "fine_amount", "label": _("Fine Amount"), "fieldtype": "Currency", "width": 120},
	]


def get_overdue_rows(filters, as_on_date):
	loan_period = frappe.db.get_single_value(DocTypes.SETTINGS, "loan_period") or 0
	if loan_period <= 0:
		# Same rule as the Library Transaction controller: no loan period configured, nothing is overdue
		return []
	fine_per_day = flt(frappe.db.get_single_value(DocTypes.SETTINGS, "fine_per_day"))

	member_condition = "AND t.member = %(member)s" if filters.get("member") else ""

	# An Issue is still open on as_on_date if no later submitted Return exists for the same book.
	# "Later" is decided by date, then creation, so a same-day Issue -> Return -> Issue sequence resolves correctly.
	open_issues = frappe.db.sql(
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
			"member": filters.get("member"),
			"issue_type": TxType.ISSUE,
			"return_type": TxType.RETURN,
		},
		as_dict=True,
	)

	rows = []
	for tx in open_issues:
		overdue_days = date_diff(as_on_date, getdate(tx.tx_date)) - loan_period
		if overdue_days > 0:
			rows.append(
				{
					"record_type": ReportRow.OVERDUE_BOOK,
					"doc_type": DocTypes.TRANSACTION,
					"status": ReportRow.OVERDUE,
					"transaction": tx.transaction,
					"book": tx.book,
					"member": tx.member,
					"tx_date": tx.tx_date,
					"days_info": overdue_days,
					"fine_amount": flt(overdue_days * fine_per_day),
				}
			)
	return rows


def get_collected_fine_rows(filters, as_on_date):
	"""Fines actually collected: paid amount of submitted Library Fine Payments up to as_on_date."""
	pay_filters = {"docstatus": 1, "payment_date": ("<=", as_on_date), "paid_amount": (">", 0)}
	if filters.get("member"):
		pay_filters["member"] = filters.get("member")

	payments = frappe.get_all(
		DocTypes.FINE_PAYMENT,
		filters=pay_filters,
		fields=["name", "book", "member", "payment_date", "paid_amount"],
		order_by="payment_date desc, creation desc",
	)

	return [
		{
			"record_type": ReportRow.COLLECTED_FINE,
			"doc_type": DocTypes.FINE_PAYMENT,
			"status": FineStatus.PAID,
			"transaction": p.name,
			"book": p.book,
			"member": p.member,
			"tx_date": p.payment_date,
			"days_info": None,
			"fine_amount": flt(p.paid_amount),
		}
		for p in payments
	]


def get_unpaid_fine_rows(filters, as_on_date):
	"""Fine still to collect on submitted Returns as on as_on_date: fine - paid - waived, when above zero."""
	member_condition = "AND t.member = %(member)s" if filters.get("member") else ""

	return frappe.db.sql(
		f"""
		SELECT * FROM (
			SELECT %(row_type)s AS record_type, 'Library Transaction' AS doc_type,
				IF(IFNULL(s.settled, 0) > 0, %(partial)s, %(unpaid)s) AS status,
				t.name AS transaction, t.book, t.member, t.date AS tx_date, NULL AS days_info,
				t.fine_amount - IFNULL(s.settled, 0) AS fine_amount
			FROM {Tables.TRANSACTION} t
			LEFT JOIN (
				SELECT library_transaction, SUM(paid_amount + waived_amount) AS settled
				FROM {Tables.FINE_PAYMENT}
				WHERE docstatus = 1 AND payment_date <= %(as_on_date)s
				GROUP BY library_transaction
			) s ON s.library_transaction = t.name
			WHERE t.docstatus = 1 AND t.type = %(return_type)s AND t.fine_amount > 0
				AND t.date <= %(as_on_date)s
				{member_condition}
		) r
		WHERE r.fine_amount > 0
		ORDER BY r.tx_date DESC
		""",
		{
			"as_on_date": as_on_date,
			"member": filters.get("member"),
			"return_type": TxType.RETURN,
			"row_type": ReportRow.UNPAID_FINE,
			"partial": FineStatus.PARTIALLY_PAID,
			"unpaid": FineStatus.UNPAID,
		},
		as_dict=True,
	)


def get_config():
	"""Report presentation settings (mode list, status colours, chart look) shared with the report JS."""
	with open(frappe.get_app_path("library_management", "library_management", "report", "overdue_books_and_fines", "report_config.json")) as f:
		return json.load(f)


@frappe.whitelist()
def get_report_config():
	"""Config for the report JS: static options from report_config.json plus names that live in constants.py."""
	return {**get_config(), "member_doctype": DocTypes.MEMBER}


def get_chart_data(data):
	"""Monthly bar chart of collected fines; None when there are no fine rows so no blank chart renders."""
	monthly_totals = defaultdict(float)
	for row in data:
		if row["record_type"] == ReportRow.COLLECTED_FINE:
			# "YYYY-MM" keys sort chronologically
			monthly_totals[getdate(row["tx_date"]).strftime("%Y-%m")] += flt(row["fine_amount"])

	if not monthly_totals:
		return None

	config = get_config()
	months = sorted(monthly_totals)
	return {
		"data": {
			"labels": [formatdate(f"{m}-01", "MMM YYYY") for m in months],
			"datasets": [{"name": _("Collected Fines"), "values": [flt(monthly_totals[m], 2) for m in months]}],
		},
		"type": "bar",
		"height": config["chart"]["height"],
		"colors": config["chart"]["colors"],
		"fieldtype": "Currency",
	}


def get_summary(data):
	overdue = [r for r in data if r["record_type"] == ReportRow.OVERDUE_BOOK]
	unpaid = [r for r in data if r["record_type"] == ReportRow.UNPAID_FINE]
	collected = [r for r in data if r["record_type"] == ReportRow.COLLECTED_FINE]

	return [
		{
			"value": len(overdue),
			"label": _("Overdue Books"),
			"datatype": "Int",
			"indicator": "Red" if overdue else "Green",
		},
		{
			"value": sum(flt(r["fine_amount"]) for r in overdue),
			"label": _("Estimated Pending Fine"),
			"datatype": "Currency",
			"indicator": "Orange",
		},
		{
			"value": sum(flt(r["fine_amount"]) for r in unpaid),
			"label": _("Unpaid Fines (Returned Books)"),
			"datatype": "Currency",
			"indicator": "Red" if unpaid else "Green",
		},
		{
			"value": sum(flt(r["fine_amount"]) for r in collected),
			"label": _("Collected Fines"),
			"datatype": "Currency",
			"indicator": "Blue",
		},
	]

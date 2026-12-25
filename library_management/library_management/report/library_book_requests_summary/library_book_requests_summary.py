import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from library_management.constants import BookRequestStatus, DocTypes

# Shown when no status is picked: requests the library still has to act on
ACTIVE_STATUSES = (BookRequestStatus.PENDING, BookRequestStatus.APPROVED, BookRequestStatus.ORDERED)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	statuses = [filters.status] if filters.status else ACTIVE_STATUSES
	data = get_data(filters, statuses)
	config = get_config()

	return get_columns(), data, None, get_chart_data(data, statuses, config), get_summary(data, statuses, config)


def get_columns():
	return [
		{"fieldname": "name", "label": _("Request ID"), "fieldtype": "Link", "options": DocTypes.BOOK_REQUEST, "width": 130},
		{"fieldname": "request_date", "label": _("Request Date"), "fieldtype": "Date", "width": 120},
		{"fieldname": "requested_by", "label": _("Member"), "fieldtype": "Link", "options": DocTypes.MEMBER, "width": 150},
		{"fieldname": "book_title", "label": _("Book Title"), "fieldtype": "Data", "width": 200},
		{"fieldname": "author", "label": _("Author"), "fieldtype": "Data", "width": 150},
		{"fieldname": "quantity", "label": _("Qty"), "fieldtype": "Int", "width": 70},
		{"fieldname": "estimated_price", "label": _("Est. Price"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "estimated_total", "label": _("Est. Total"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 110},
	]


def get_data(filters, statuses):
	# No docstatus filter: cancelling a request sets it to Rejected, so only that filter shows cancelled ones
	conditions = [["status", "in", statuses]]
	if filters.requested_by:
		conditions.append(["requested_by", "=", filters.requested_by])
	if filters.from_date:
		conditions.append(["request_date", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["request_date", "<=", filters.to_date])

	rows = frappe.get_list(
		DocTypes.BOOK_REQUEST,
		filters=conditions,
		fields=["name", "request_date", "requested_by", "book_title", "author", "quantity", "estimated_price", "status"],
		order_by="request_date desc, creation desc",
		limit=0,
	)
	for row in rows:
		row.estimated_total = cint(row.quantity) * flt(row.estimated_price)

	# Stable sort: newest first is kept within each status
	rows.sort(key=lambda row: statuses.index(row.status))
	return rows


def get_summary(data, statuses, config):
	cards = [
		{
			"value": sum(1 for row in data if row.status == status),
			"label": _(status),
			"datatype": "Int",
			"indicator": config["status_colors"].get(status),
		}
		for status in statuses
	]
	cards.append(
		{
			"value": sum(row.estimated_total for row in data),
			"label": _("Est. Budget"),
			"datatype": "Currency",
			"indicator": config["budget_indicator"],
		}
	)
	return cards


def get_chart_data(data, statuses, config):
	if not data:
		return None

	return {
		"data": {
			"labels": [_(status) for status in statuses],
			"datasets": [
				{
					"name": _("Requested Qty"),
					"values": [sum(cint(row.quantity) for row in data if row.status == status) for status in statuses],
				}
			],
		},
		**config["chart"],
	}


def get_config():
	"""Colours and chart look, shared with the report JS."""
	with open(frappe.get_app_path("library_management", "library_management", "report", "library_book_requests_summary", "report_config.json")) as f:
		return json.load(f)


@frappe.whitelist()
def get_report_config():
	"""Config for the report JS plus names that are defined by the DocTypes."""
	status = frappe.get_meta(DocTypes.BOOK_REQUEST).get_field("status")
	return {**get_config(), "member_doctype": DocTypes.MEMBER, "statuses": status.options.split("\n")}

import json

import frappe
from frappe import _
from frappe.utils import cint

from library_management.constants import DocTypes, Tables, TxType


def execute(filters=None):
	filters = frappe._dict(filters or {})

	columns = get_columns()
	rows = get_book_stock_rows(filters)
	config = get_config()
	chart = get_chart_data(rows, config)
	report_summary = get_summary(rows, config)

	return columns, rows, None, chart, report_summary


def get_columns():
	return [
		{
			"fieldname": "book",
			"label": _("Book"),
			"fieldtype": "Link",
			"options": DocTypes.BOOK,
			"width": 170,
		},
		{
			"fieldname": "title",
			"label": _("Title"),
			"fieldtype": "Data",
			"width": 200,
		},
		{
			"fieldname": "status",
			"label": _("Status"),
			"fieldtype": "Data",
			"width": 120,
		},
		{
			"fieldname": "total_copies",
			"label": _("Total Copies"),
			"fieldtype": "Int",
			"width": 120,
		},
		{
			"fieldname": "damaged_copies",
			"label": _("Damaged"),
			"fieldtype": "Int",
			"width": 110,
		},
		{
			"fieldname": "lost_copies",
			"label": _("Lost"),
			"fieldtype": "Int",
			"width": 100,
		},
		{
			"fieldname": "issued_copies",
			"label": _("Issued"),
			"fieldtype": "Int",
			"width": 100,
		},
		{
			"fieldname": "usable_copies",
			"label": _("Usable Copies"),
			"fieldtype": "Int",
			"width": 130,
		},
	]


def get_book_stock_rows(filters):
	conditions = ["1=1"]
	params = {"issue": TxType.ISSUE, "return": TxType.RETURN}

	if filters.get("book"):
		conditions.append("b.name = %(book)s")
		params["book"] = filters.get("book")

	if filters.get("status"):
		conditions.append("b.status = %(status)s")
		params["status"] = filters.get("status")

	where_clause = " AND ".join(conditions)

	books = frappe.db.sql(
		f"""
		SELECT
			b.name AS book,
			b.title,
			b.status,
			IFNULL(b.total_copies, 0) AS total_copies,
			IFNULL(b.damaged_copies, 0) AS damaged_copies,
			IFNULL(b.lost_copies, 0) AS lost_copies,
			GREATEST(
				0,
				IFNULL((
					SELECT
						SUM(CASE WHEN t.type = %(issue)s THEN 1 ELSE -1 END)
					FROM {Tables.TRANSACTION} t
					WHERE t.docstatus = 1
						AND t.book = b.name
						AND t.type IN (%(issue)s, %(return)s)
				), 0)
			) AS issued_copies
		FROM {Tables.BOOK} b
		WHERE {where_clause}
		ORDER BY b.name ASC
		""",
		params,
		as_dict=True,
	)

	data = []
	for row in books:
		total = cint(row.total_copies)
		damaged = cint(row.damaged_copies)
		lost = cint(row.lost_copies)
		issued = cint(row.issued_copies)
		usable = max(0, total - damaged - lost - issued)

		if filters.get("only_low_stock") and usable > 0:
			continue

		data.append(
			{
				"book": row.book,
				"title": row.title,
				"status": row.status,
				"total_copies": total,
				"damaged_copies": damaged,
				"lost_copies": lost,
				"issued_copies": issued,
				"usable_copies": usable,
			}
		)

	return data


def get_summary(rows, config):
	labels = {c["fieldname"]: c["label"] for c in get_columns()}
	return [
		{
			"value": sum(cint(r.get(fieldname)) for r in rows),
			"label": labels[fieldname],
			"datatype": "Int",
			"indicator": indicator,
		}
		for fieldname, indicator in config["summary_indicators"].items()
	]


def get_chart_data(rows, config):
	if not rows:
		return None

	chart = config["chart"]
	top_rows = rows[: chart["rows"]]
	return {
		"data": {
			"labels": [r["book"] for r in top_rows],
			"datasets": [
				{"name": _("Usable"), "values": [r["usable_copies"] for r in top_rows]},
				{"name": _("Damaged"), "values": [r["damaged_copies"] for r in top_rows]},
				{"name": _("Lost"), "values": [r["lost_copies"] for r in top_rows]},
			],
		},
		"type": chart["type"],
		"height": chart["height"],
	}


def get_config():
	"""Thresholds, colours and chart look, shared with the report JS."""
	with open(frappe.get_app_path("library_management", "library_management", "report", "book_stock_balance", "report_config.json")) as f:
		return json.load(f)


@frappe.whitelist()
def get_report_config():
	"""Config for the report JS plus names that are defined by the DocTypes."""
	status = frappe.get_meta(DocTypes.BOOK).get_field("status")
	return {**get_config(), "book_doctype": DocTypes.BOOK, "statuses": status.options.split("\n")}

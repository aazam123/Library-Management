import frappe

from library_management.constants import MODULE


def load_report_config(report):
	"""Thresholds, colours and chart look of a report: the report_config.json in its folder."""
	return frappe.get_file_json(
		frappe.get_app_path(MODULE, MODULE, "report", frappe.scrub(report), "report_config.json")
	)

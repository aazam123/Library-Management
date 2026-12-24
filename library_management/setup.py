import json

import frappe

from library_management.constants import (
	LIBRARIAN_ROLE,
	MODULE,
	OPTION_SOURCES,
	DocTypes,
	ReportMode,
)


def ensure_roles():
	"""Roles must exist before DocType permissions referencing them are synced."""
	if not frappe.db.exists("Role", LIBRARIAN_ROLE):
		frappe.get_doc(doctype="Role", role_name=LIBRARIAN_ROLE, desk_access=1).insert(ignore_permissions=True)


def ensure_settings_defaults():
	"""Persist every Library Settings default that was never stored.

	A Single DocType only returns values that were saved; an untouched field reads as empty
	(0 for a Check), so without this the code would need fallback literals for fresh sites.
	Runs on install and on every migrate; fields the user has already saved are left alone.
	"""
	stored = {row[0] for row in frappe.db.sql("SELECT field FROM tabSingles WHERE doctype = %s", DocTypes.SETTINGS)}
	for df in frappe.get_meta(DocTypes.SETTINGS).fields:
		if df.default is not None and df.fieldname not in stored and df.fieldtype not in frappe.model.no_value_fields:
			frappe.db.set_single_value(DocTypes.SETTINGS, df.fieldname, df.default)


def verify_constants():
	"""Fail the migrate if constants.py no longer matches the DocType options / report config."""
	problems = []

	for cls, (doctype, fieldname) in OPTION_SOURCES.items():
		declared = {v for k, v in vars(cls).items() if not k.startswith("_")}
		options = {o for o in (frappe.get_meta(doctype).get_field(fieldname).options or "").split("\n") if o}
		if declared != options:
			problems.append(f"{cls.__name__} {sorted(declared)} != {doctype}.{fieldname} options {sorted(options)}")

	with open(frappe.get_app_path("library_management", "library_management", "report", "overdue_books_and_fines", "report_config.json")) as f:
		modes = set(json.load(f)["report_modes"])
	declared = {v for k, v in vars(ReportMode).items() if not k.startswith("_")}
	if declared != modes:
		problems.append(f"ReportMode {sorted(declared)} != report_config.json report_modes {sorted(modes)}")

	# Number card / chart filters are stored as data; make sure every Select value they filter on still exists
	for doctype in ("Number Card", "Dashboard Chart"):
		for row in frappe.get_all(doctype, filters={"module": MODULE, "is_standard": 1}, fields=["name", "filters_json"]):
			for ref_doctype, fieldname, operator, value, *_ in json.loads(row.filters_json or "[]"):
				df = frappe.get_meta(ref_doctype).get_field(fieldname)
				if df and df.fieldtype == "Select" and operator == "=" and value not in (df.options or "").split("\n"):
					problems.append(f"{doctype} {row.name}: {ref_doctype}.{fieldname} = {value!r} is not an option")

	if problems:
		frappe.throw("constants.py is out of sync:<br>" + "<br>".join(problems))

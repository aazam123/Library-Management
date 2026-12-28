from dataclasses import dataclass, field

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, formatdate, get_first_day, getdate, nowdate

from library_management.constants import (
	OPEN_REQUEST_STATUSES,
	BookStatus,
	DamageType,
	DocTypes,
	ReadingLogStatus,
	Reports,
	ReservationStatus,
	StockEntryType,
	TxType,
	Workspaces,
)
from library_management.library_management.card_methods import get_memberships_due_for_renewal
from library_management.library_management.doctype.library_book_review.library_book_review import get_max_stars
from library_management.library_management.report.overdue_books_and_fines.overdue_books_and_fines import (
	get_overdue_rows,
)
from library_management.report_config import load_report_config

SUBMITTED = {"docstatus": 1}
DRAFT = {"docstatus": 0}
CANCELLED = {"docstatus": 2}

UNIT_FIELDTYPES = {"Count": "Int", "Amount": "Currency", "Hours": "Float", "Stars": "Float"}


@dataclass
class Metric:
	"""One line of the report.

	With a date_field it covers the selected period and is compared with the period before it;
	without one it is the position as of today.
	"""

	label: str
	doctype: str
	date_field: str | None = None
	filters: dict = field(default_factory=dict)
	aggregate: str = "count(name)"
	unit: str = "Count"
	# Short name for the chart of all modules; only metrics having one are shown there
	headline: str | None = None
	# For values that are not a plain aggregate
	getter: object = None

	def get_value(self, period=None):
		if self.getter:
			return flt(self.getter())
		filters = dict(self.filters)
		if period:
			filters[self.date_field] = ("between", period)
		# get_list, so that role and user permissions apply
		value = frappe.get_list(self.doctype, filters=filters, fields=[f"{self.aggregate} as value"])[0].value
		if self.unit == "Stars":
			value = flt(value) * get_max_stars()
		return flt(value, 2)


def get_modules():
	"""Workspace -> its metrics, in sidebar order."""
	today = nowdate()
	tx, stock, charge = DocTypes.TRANSACTION, DocTypes.STOCK_ENTRY, DocTypes.DAMAGE_CHARGE
	reservation, renewal, waiver = DocTypes.RESERVATION, DocTypes.MEMBERSHIP_RENEWAL, DocTypes.FINE_WAIVER
	transfer, log = DocTypes.BOOK_TRANSFER, DocTypes.READING_LOG
	review, notice = DocTypes.BOOK_REVIEW, DocTypes.NOTICE
	low_rating = load_report_config(Reports.MIS)["low_rating_stars"] / get_max_stars()

	return {
		Workspaces.LIBRARY: [
			Metric("Total Books", DocTypes.BOOK),
			Metric("Issued Books", DocTypes.BOOK, filters={"status": BookStatus.ISSUED}),
			Metric("Overdue Books", tx, getter=lambda: len(get_overdue_rows(frappe._dict(), getdate(today)))),
			Metric("Total Members", DocTypes.MEMBER),
			Metric("Outstanding from Members", DocTypes.MEMBER, aggregate="sum(outstanding_fine)", unit="Amount"),
			Metric("Available Books", DocTypes.BOOK, filters={"status": BookStatus.AVAILABLE}),
			Metric(
				"Memberships Valid Today",
				DocTypes.MEMBERSHIP,
				filters={**SUBMITTED, "from_date": ("<=", today), "to_date": (">=", today)},
			),
		],
		Workspaces.MANAGEMENT: [
			Metric("Books Issued", tx, "date", {**SUBMITTED, "type": TxType.ISSUE}, headline="Issued"),
			Metric("Books Returned", tx, "date", {**SUBMITTED, "type": TxType.RETURN}, headline="Returned"),
			Metric(
				"Overdue Fines Charged",
				tx,
				"date",
				{**SUBMITTED, "type": TxType.RETURN},
				"sum(fine_amount)",
				"Amount",
			),
			Metric(
				"Fines Collected", DocTypes.FINE_PAYMENT, "payment_date", SUBMITTED, "sum(paid_amount)", "Amount"
			),
			Metric("New Members", DocTypes.MEMBER, "creation"),
			Metric("Memberships Started", DocTypes.MEMBERSHIP, "from_date", SUBMITTED),
			Metric("New Books Added", DocTypes.BOOK, "creation"),
			*(
				Metric(f"Copies {kind}", stock, "entry_date", {**SUBMITTED, "entry_type": entry_type}, "sum(quantity)")
				for kind, entry_type in (
					("Purchased", StockEntryType.PURCHASE),
					("Damaged", StockEntryType.DAMAGED),
					("Lost", StockEntryType.LOST),
					("Found", StockEntryType.FOUND),
				)
			),
			Metric("New Book Requests", DocTypes.BOOK_REQUEST, "request_date"),
			Metric("Open Book Requests", DocTypes.BOOK_REQUEST, filters={"status": ("in", OPEN_REQUEST_STATUSES)}),
		],
		Workspaces.RESERVATIONS: [
			Metric("Reservations Made", reservation, "reservation_date", {"docstatus": ("!=", 0)}, headline="Reserved"),
			Metric("Reservations Fulfilled", reservation, "reservation_date", {"status": ReservationStatus.FULFILLED}),
			Metric("Reservations Expired", reservation, "reservation_date", {"status": ReservationStatus.EXPIRED}),
			Metric("Reservations Cancelled", reservation, "reservation_date", CANCELLED),
			Metric(
				"Active Reservations", reservation, filters={**SUBMITTED, "status": ReservationStatus.RESERVED}
			),
		],
		Workspaces.BOOK_REVIEWS: [
			Metric("Reviews Received", review, "review_date", headline="Reviews"),
			Metric("Average Rating", review, "review_date", aggregate="avg(rating)", unit="Stars"),
			Metric("Five Star Reviews", review, "review_date", {"rating": 1}),
			Metric("Low Ratings", review, "review_date", {"rating": ("<=", low_rating)}),
		],
		Workspaces.NOTICES: [
			Metric("Notices Published", notice, "publish_from", headline="Notices"),
			Metric("Active Notices", notice, filters={"publish_from": ("<=", today), "publish_to": (">=", today)}),
			Metric("Upcoming Notices", notice, filters={"publish_from": (">", today)}),
		],
		Workspaces.MEMBERSHIP_RENEWALS: [
			Metric("Renewals Completed", renewal, "renewal_date", SUBMITTED, headline="Renewals"),
			Metric("Renewal Fees Collected", renewal, "renewal_date", SUBMITTED, "sum(renewal_fee)", "Amount"),
			Metric("Renewals Cancelled", renewal, "renewal_date", CANCELLED),
			Metric("Draft Renewals", renewal, filters=DRAFT),
			Metric(
				"Due for Renewal", DocTypes.MEMBERSHIP, getter=lambda: get_memberships_due_for_renewal()["value"]
			),
		],
		Workspaces.FINE_WAIVERS: [
			Metric("Waivers Approved", waiver, "waiver_date", SUBMITTED, headline="Waivers"),
			Metric("Approved Waiver Amount", waiver, "waiver_date", SUBMITTED, "sum(waived_amount)", "Amount"),
			Metric("Waivers Cancelled", waiver, "waiver_date", CANCELLED),
			Metric("Draft Waivers", waiver, filters=DRAFT),
		],
		Workspaces.BOOK_TRANSFERS: [
			Metric("Transfers Completed", transfer, "transfer_date", SUBMITTED, headline="Transfers"),
			Metric("Transfers Cancelled", transfer, "transfer_date", CANCELLED),
			Metric("Draft Transfers", transfer, filters=DRAFT),
			Metric("Books Without Location", DocTypes.BOOK, filters={"location": ("is", "not set")}),
		],
		Workspaces.DAMAGE_CHARGES: [
			Metric("Damage Charges Made", charge, "charge_date", SUBMITTED, headline="Damages"),
			Metric("Damage Charge Amount", charge, "charge_date", SUBMITTED, "sum(charge_amount)", "Amount"),
			*(
				Metric(
					f"{damage_type} Copies Charged",
					charge,
					"charge_date",
					{**SUBMITTED, "damage_type": damage_type},
					"sum(quantity)",
				)
				for damage_type in (DamageType.DAMAGED, DamageType.LOST)
			),
			Metric("Damage Charges Cancelled", charge, "charge_date", CANCELLED),
			Metric("Draft Damage Charges", charge, filters=DRAFT),
		],
		Workspaces.READING_LOGS: [
			Metric("Reading Room Visits", log, "check_in", headline="Visits"),
			Metric("Reading Hours", log, "check_in", aggregate="sum(hours_spent)", unit="Hours"),
			Metric(
				"Average Hours per Visit",
				log,
				"check_in",
				{"status": ReadingLogStatus.CHECKED_OUT},
				"avg(hours_spent)",
				"Hours",
			),
			Metric("Currently Checked In", log, filters={"status": ReadingLogStatus.CHECKED_IN}),
		],
	}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	period, previous = get_periods(filters)
	data = get_data(filters.module, period, previous)
	return get_columns(), data, get_message(period, previous), get_chart_data(data, filters.module), get_summary(data)


def get_periods(filters):
	"""The selected dates (this month so far by default) and the same number of days just before them."""
	to_date = getdate(filters.to_date or nowdate())
	from_date = getdate(filters.from_date or get_first_day(to_date))
	if from_date > to_date:
		frappe.throw(_("From Date cannot be after To Date."))
	days = date_diff(to_date, from_date) + 1
	return (from_date, to_date), (add_days(from_date, -days), add_days(from_date, -1))


def get_message(period, previous):
	return _("Selected Period: {0} to {1}. Previous Period: {2} to {3}.").format(
		*(formatdate(date) for date in (*period, *previous))
	)


def get_columns():
	return [
		{"fieldname": "module", "label": _("Module"), "fieldtype": "Data", "width": 220},
		{"fieldname": "particular", "label": _("Particulars"), "fieldtype": "Data", "width": 220},
		{"fieldname": "basis", "label": _("Basis"), "fieldtype": "Data", "width": 130},
		{"fieldname": "unit", "label": _("Unit"), "fieldtype": "Data", "width": 90},
		{"fieldname": "value", "label": _("Value"), "fieldtype": "Float", "width": 150},
		{"fieldname": "previous", "label": _("Previous Period"), "fieldtype": "Float", "width": 150},
		{"fieldname": "change", "label": _("Change %"), "fieldtype": "Float", "precision": 1, "width": 130},
	]


def get_data(module, period, previous):
	modules = get_modules()
	if module and module not in modules:
		frappe.throw(_("Unknown module: {0}").format(module))

	rows = []
	for name in [module] if module else modules:
		for metric in modules[name]:
			row = frappe._dict(
				module=_(name),
				particular=_(metric.label),
				basis=_("Selected Period") if metric.date_field else _("As of Today"),
				unit=_(metric.unit),
				fieldtype=UNIT_FIELDTYPES[metric.unit],
				value=metric.get_value(period if metric.date_field else None),
				previous=None,
				change=None,
				workspace=name,
				headline=_(metric.headline) if metric.headline else None,
			)
			if metric.date_field:
				row.previous = metric.get_value(previous)
				# Growth over zero has no percentage
				if row.previous:
					row.change = flt((row.value - row.previous) * 100 / row.previous, 1)
			rows.append(row)
	return rows


def get_summary(data):
	"""The first rows as cards, as many as there are colours for."""
	return [
		{"label": row.particular, "value": row.value, "datatype": row.fieldtype, "indicator": color}
		for row, color in zip(data, load_report_config(Reports.MIS)["summary_indicators"], strict=False)
	]


def get_chart_data(data, module):
	"""Selected against previous period: one headline count per module, or every count of the chosen module."""
	rows = [
		row for row in data if row.previous is not None and row.fieldtype == "Int" and (module or row.headline)
	]
	if not any(row.value or row.previous for row in rows):
		return None

	return {
		"data": {
			"labels": [row.particular if module else row.headline for row in rows],
			"datasets": [
				{"name": _("Selected Period"), "values": [row.value for row in rows]},
				{"name": _("Previous Period"), "values": [row.previous for row in rows]},
			],
		},
		**load_report_config(Reports.MIS)["chart"],
	}


@frappe.whitelist()
def get_report_config():
	"""Modules for the report's filter with the colour of each module's workspace, and the Change % colours."""
	modules = list(get_modules())
	colors = frappe.get_all(
		"Workspace", filters={"name": ("in", modules)}, fields=["name", "indicator_color"], as_list=True
	)
	return {
		"modules": modules,
		"colors": dict(colors),
		"change_colors": load_report_config(Reports.MIS)["change_colors"],
	}

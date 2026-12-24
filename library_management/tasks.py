from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, getdate, nowdate

from library_management.constants import DocTypes
from library_management.library_management.report.overdue_books_and_fines.overdue_books_and_fines import (
	get_overdue_rows,
)

EMAIL_TEMPLATE = "overdue_reminder"


def send_overdue_reminders():
	"""Email each member one combined reminder for all their overdue books.

	Overdue rows come from the same query as the "Overdue Books and Fines" report,
	so the email and the report never disagree. Wording and the on/off switch live in
	Library Settings; the layout is templates/emails/overdue_reminder.html.
	"""
	settings = frappe.get_single(DocTypes.SETTINGS)
	if not settings.send_overdue_reminders:
		return

	rows = get_overdue_rows(frappe._dict(), getdate(nowdate()))

	by_member = defaultdict(list)
	for row in rows:
		by_member[row["member"]].append(row)

	for member, overdue in by_member.items():
		full_name, email = frappe.db.get_value(DocTypes.MEMBER, member, ["full_name", "email"])
		if not email:
			continue

		titles = dict(
			frappe.get_all(
				DocTypes.BOOK,
				filters={"name": ("in", [r["book"] for r in overdue])},
				fields=["name", "title"],
				as_list=True,
			)
		)

		frappe.sendmail(
			recipients=[email],
			subject=settings.reminder_subject,
			template=EMAIL_TEMPLATE,
			args={
				"full_name": full_name,
				"intro": settings.reminder_intro,
				"library_name": settings.library_name,
				"headings": [_(DocTypes.BOOK), _("Issue Date"), _("Overdue By"), _("Est. Fine")],
				"rows": [
					{
						"title": titles.get(r["book"]) or r["book"],
						"issue_date": r["tx_date"],
						"overdue_days": r["days_info"],
						"fine": fmt_money(r["fine_amount"]),
					}
					for r in overdue
				],
				"total_fine": fmt_money(sum(flt(r["fine_amount"]) for r in overdue)),
			},
			reference_doctype=DocTypes.MEMBER,
			reference_name=member,
		)

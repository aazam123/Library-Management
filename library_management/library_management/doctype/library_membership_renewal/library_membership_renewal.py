import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_months, cint, flt, formatdate, getdate, nowdate

from library_management.constants import DocTypes, RenewalStatus


class LibraryMembershipRenewal(Document):
	def validate(self):
		# Amending copies every field, so clear the ones only a submit may set
		self.status = RenewalStatus.DRAFT
		self.new_membership = None

		suggested = suggest_renewal(self.member)
		self.previous_membership = suggested["previous_membership"]
		if not self.new_from_date:
			self.new_from_date = suggested["new_from_date"]
		if not self.new_to_date:
			self.new_to_date = get_renewal_end(self.new_from_date)

		if getdate(self.new_to_date) <= getdate(self.new_from_date):
			frappe.throw(_("New To Date must be after New From Date."))
		if flt(self.renewal_fee) < 0:
			frappe.throw(_("Renewal Fee cannot be negative."))

	def on_submit(self):
		# Library Membership itself rejects a period that overlaps another active membership
		membership = frappe.get_doc(
			{
				"doctype": DocTypes.MEMBERSHIP,
				"member": self.member,
				"from_date": self.new_from_date,
				"to_date": self.new_to_date,
				"paid": 1 if flt(self.renewal_fee) > 0 else 0,
			}
		)
		membership.insert()
		membership.submit()
		self.db_set({"status": RenewalStatus.RENEWED, "new_membership": membership.name})
		self.queue_renewal_email()

	def on_cancel(self):
		frappe.get_doc(DocTypes.MEMBERSHIP, self.new_membership).cancel()
		self.db_set("status", RenewalStatus.CANCELLED)

	def queue_renewal_email(self):
		"""Email from a background job: a missing Email Account must never stop the renewal."""
		if not frappe.db.get_single_value(DocTypes.SETTINGS, "send_renewal_notifications"):
			return
		if not frappe.db.get_value(DocTypes.MEMBER, self.member, "email"):
			return
		frappe.enqueue(send_renewal_email, queue="short", enqueue_after_commit=True, renewal=self.name)


def send_renewal_email(renewal):
	"""Background job: tell the member the period of the renewed membership."""
	doc = frappe.get_doc(DocTypes.MEMBERSHIP_RENEWAL, renewal)
	if doc.docstatus != 1:
		# cancelled before the job ran
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	full_name, email = frappe.db.get_value(DocTypes.MEMBER, doc.member, ["full_name", "email"])
	frappe.sendmail(
		recipients=[email],
		subject=f"{settings.renewal_subject} - {doc.new_membership}",
		template="membership_renewed",
		args={
			"full_name": full_name,
			"message": settings.renewal_message,
			"membership": doc.new_membership,
			"from_date": formatdate(doc.new_from_date),
			"to_date": formatdate(doc.new_to_date),
			"library_name": settings.library_name,
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)


def get_renewal_end(start):
	"""End of a renewal that starts on `start`, by the period set in Library Settings."""
	return add_months(start, cint(frappe.db.get_single_value(DocTypes.SETTINGS, "renewal_months")))


def suggest_renewal(member):
	"""Latest membership of the member and the renewal period that follows it.

	A membership that has already lapsed is renewed from today, so the member does not pay for the gap.
	"""
	latest = frappe.get_all(
		DocTypes.MEMBERSHIP,
		filters={"member": member, "docstatus": 1},
		fields=["name", "to_date"],
		order_by="to_date desc",
		limit=1,
	)
	start = getdate(nowdate())
	if latest:
		start = max(start, getdate(add_days(latest[0].to_date, 1)))
	return {
		"previous_membership": latest[0].name if latest else None,
		"new_from_date": start,
		"new_to_date": get_renewal_end(start),
	}


@frappe.whitelist()
def get_renewal_defaults(member):
	frappe.has_permission(DocTypes.MEMBERSHIP, "read", throw=True)
	return suggest_renewal(member)

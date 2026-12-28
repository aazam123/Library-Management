import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from library_management.constants import DocTypes, WaiverStatus
from library_management.fines import check_settlement, refresh_fine_status


class LibraryFineWaiver(Document):
	def validate(self):
		self.status = WaiverStatus.DRAFT
		if flt(self.waived_amount) <= 0:
			frappe.throw(_("Waived Amount must be greater than zero."))
		self.check_settlement()

	def before_submit(self):
		self.check_settlement(lock=True)

	def on_submit(self):
		self.db_set("status", WaiverStatus.APPROVED)
		refresh_fine_status(self.transaction)
		self.queue_status_email()

	def on_cancel(self):
		self.db_set("status", WaiverStatus.CANCELLED)
		refresh_fine_status(self.transaction)
		self.queue_status_email()

	def queue_status_email(self):
		"""Email from a background job: a missing Email Account must never stop the waiver or its cancel."""
		if not frappe.db.get_single_value(DocTypes.SETTINGS, "send_waiver_notifications"):
			return
		if not frappe.db.get_value(DocTypes.MEMBER, self.library_member, "email"):
			return
		frappe.enqueue(
			send_waiver_email, queue="short", enqueue_after_commit=True, waiver=self.name, status=self.status
		)

	def check_settlement(self, lock=False):
		return check_settlement(
			self, self.transaction, self.library_member, self.waiver_date, self.waived_amount, lock=lock
		)


def send_waiver_email(waiver, status):
	"""Background job: tell the member that the waiver was approved or cancelled."""
	doc = frappe.get_doc(DocTypes.FINE_WAIVER, waiver)
	if doc.status != status:
		# cancelled before the approval mail was sent
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	if status == WaiverStatus.CANCELLED:
		subject, message = settings.waiver_cancelled_subject, settings.waiver_cancelled_message
	else:
		subject, message = settings.waiver_subject, settings.waiver_message

	full_name, email = frappe.db.get_value(DocTypes.MEMBER, doc.library_member, ["full_name", "email"])
	frappe.sendmail(
		recipients=[email],
		subject=f"{subject} - {doc.name}",
		template="fine_waiver",
		args={
			"full_name": full_name,
			"message": message,
			"waiver": doc.name,
			"transaction": doc.transaction,
			"amount": fmt_money(doc.waived_amount, currency=frappe.db.get_default("currency")),
			"library_name": settings.library_name,
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)

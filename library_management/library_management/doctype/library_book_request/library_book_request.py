import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from library_management.constants import (
	OPEN_REQUEST_STATUSES,
	BookRequestStatus,
	DocTypes,
	StockEntryType,
)


class LibraryBookRequest(Document):
	def onload(self):
		# Tells the form which Stock Entry its button creates; absent once the request is closed
		if self.docstatus == 1 and self.status in OPEN_REQUEST_STATUSES:
			self.set_onload(
				"stock_entry",
				{
					"doctype": DocTypes.STOCK_ENTRY,
					"values": {
						"entry_type": StockEntryType.PURCHASE,
						"quantity": self.quantity,
						"remarks": _("Against Book Request {0}").format(self.name),
					},
				},
			)

	def validate(self):
		if cint(self.quantity) <= 0:
			frappe.throw(_("Quantity must be greater than zero."))

		if self.isbn:
			existing = frappe.db.exists(
				DocTypes.BOOK_REQUEST,
				{
					"isbn": self.isbn,
					"requested_by": self.requested_by,
					"status": ("in", OPEN_REQUEST_STATUSES),
					"docstatus": ("!=", 2),
					"name": ("!=", self.name),
				},
			)
			if existing:
				frappe.throw(
					_("An active request ({0}) for this ISBN already exists for {1}.").format(
						existing, self.requested_by
					)
				)

	def on_submit(self):
		if self.status == BookRequestStatus.PENDING:
			self.db_set("status", BookRequestStatus.APPROVED)

	def on_update_after_submit(self):
		if self.status == BookRequestStatus.RECEIVED and not self.linked_book:
			frappe.msgprint(
				_("Tip: Link the newly created Book in 'Linked Book' to notify the member automatically."),
				indicator="blue",
			)

		# Only the save that completes the arrival sends the email, not every later save
		if self.has_arrived() and not self.get_doc_before_save().has_arrived():
			self.queue_arrival_email()

	def on_cancel(self):
		self.db_set("status", BookRequestStatus.REJECTED)

	def has_arrived(self):
		return self.status == BookRequestStatus.RECEIVED and bool(self.linked_book)

	def queue_arrival_email(self):
		"""Email from a background job: a missing Email Account must never stop the save."""
		if not frappe.db.get_single_value(DocTypes.SETTINGS, "send_request_notifications"):
			return
		if not frappe.db.get_value(DocTypes.MEMBER, self.requested_by, "email"):
			return
		frappe.enqueue(send_arrival_email, queue="short", enqueue_after_commit=True, request=self.name)


def send_arrival_email(request):
	"""Background job: tell the member that the requested book is in the catalog."""
	doc = frappe.get_doc(DocTypes.BOOK_REQUEST, request)
	if not doc.has_arrived():
		# changed or cancelled before the job ran
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	full_name, email = frappe.db.get_value(DocTypes.MEMBER, doc.requested_by, ["full_name", "email"])
	frappe.sendmail(
		recipients=[email],
		subject=f"{settings.request_subject} - {doc.book_title}",
		template="book_arrived",
		args={
			"full_name": full_name,
			"message": settings.request_message,
			"book_title": doc.book_title,
			"book": doc.linked_book,
			"library_name": settings.library_name,
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)

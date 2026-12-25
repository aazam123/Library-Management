import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class LibraryBookRequest(Document):
	def validate(self):
		if cint(self.quantity) <= 0:
			frappe.throw(_("Quantity must be greater than zero."))

		if self.isbn:
			existing = frappe.db.exists(
				"Library Book Request",
				{
					"isbn": self.isbn,
					"requested_by": self.requested_by,
					"status": ("in", ["Pending", "Approved", "Ordered"]),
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

		if self.status == "Received" and not self.linked_book:
			frappe.msgprint(
				_("Tip: Link the newly created Book in 'Linked Book' to notify the member automatically."),
				indicator="blue",
			)

	def on_submit(self):
		if self.status == "Pending":
			self.db_set("status", "Approved")

	def on_update_after_submit(self):
		if self.status == "Received" and self.linked_book:
			self.notify_member_book_arrived()

	def on_cancel(self):
		self.db_set("status", "Rejected")

	def notify_member_book_arrived(self):
		member_email, member_name = frappe.db.get_value(
			"Library Member", self.requested_by, ["email", "full_name"]
		)
		if not member_email:
			return

		frappe.sendmail(
			recipients=[member_email],
			subject=_("Your Requested Book Is Now Available: {0}").format(self.book_title),
			message=_(
				"<p>Hi {0},</p>"
				"<p>The book you requested (<b>{1}</b>) has arrived and been added to our library catalog as <b>{2}</b>.</p>"
				"<p>You can visit the library to borrow it.</p>"
			).format(member_name or "Member", self.book_title, self.linked_book),
		)
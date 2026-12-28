import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, formatdate, getdate, now, nowdate

from library_management.constants import DocTypes


class LibraryNotice(Document):
	def validate(self):
		if getdate(self.publish_to) < getdate(self.publish_from):
			frappe.throw(_("Publish To cannot be before Publish From."))

	def on_update(self):
		if self.is_email_due():
			queue_notice_email(self.name)

	def is_email_due(self):
		return (
			self.send_email
			and not self.emailed_on
			and getdate(self.publish_from) <= getdate(nowdate()) <= getdate(self.publish_to)
		)


def get_published_notices():
	"""Notices visible today, pinned ones first, up to the limit in Library Settings."""
	today = nowdate()
	return frappe.get_all(
		DocTypes.NOTICE,
		filters={"publish_from": ("<=", today), "publish_to": (">=", today)},
		fields=["title", "notice_type", "message", "is_pinned", "publish_from"],
		order_by="is_pinned desc, publish_from desc, creation desc",
		limit=cint(frappe.db.get_single_value(DocTypes.SETTINGS, "portal_notice_limit")),
	)


def queue_notice_email(notice):
	"""Send after commit in a worker, so a mail problem never blocks saving the notice."""
	frappe.enqueue(send_notice_email, queue="short", enqueue_after_commit=True, notice=notice)


def send_notice_email(notice):
	# The lock makes a second job for the same notice wait, then see emailed_on and stop
	doc = frappe.get_doc(DocTypes.NOTICE, notice, for_update=True)
	if not doc.is_email_due():
		return

	recipients = get_active_member_emails()
	if not recipients:
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	frappe.sendmail(
		recipients=recipients,
		subject=f"{settings.notice_subject or ''} {doc.title}".strip(),
		template="library_notice",
		args={
			"title": doc.title,
			"notice_type": _(doc.notice_type),
			"message": doc.message,
			"valid_from": formatdate(doc.publish_from),
			"valid_to": formatdate(doc.publish_to),
			"library_name": settings.library_name,
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)
	doc.db_set("emailed_on", now())


def get_active_member_emails():
	today = nowdate()
	members = frappe.get_all(
		DocTypes.MEMBERSHIP,
		filters={"docstatus": 1, "from_date": ("<=", today), "to_date": (">=", today)},
		pluck="member",
		distinct=True,
	)
	return frappe.get_all(
		DocTypes.MEMBER,
		filters={"name": ("in", members), "email": ("is", "set")},
		pluck="email",
		distinct=True,
	)

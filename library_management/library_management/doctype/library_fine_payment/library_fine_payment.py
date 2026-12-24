import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money, formatdate, getdate, nowdate

from library_management.constants import DocTypes, FineStatus, Tables, TxType
from library_management.fines import get_settled, refresh_fine_status


class LibraryFinePayment(Document):
	def validate(self):
		tx = self.get_transaction()

		if tx.docstatus != 1 or tx.type != TxType.RETURN:
			frappe.throw(_("Fine payment can only be linked to a submitted Return transaction."))
		if flt(tx.fine_amount) <= 0:
			frappe.throw(_("Transaction {0} has no fine to pay.").format(self.library_transaction))
		if self.member and self.member != tx.member:
			frappe.throw(_("Member does not match the selected Library Transaction."))
		if getdate(self.payment_date) < getdate(tx.date):
			frappe.throw(_("Payment date cannot be before the return date ({0}).").format(tx.date))

		self.member = tx.member
		self.fine_amount = flt(tx.fine_amount)
		self.validate_amounts()

	def before_submit(self):
		# Lock the Return row so two payments for the same fine cannot both fit under the fine amount
		self.get_transaction(lock=True)
		self.validate_amounts()

	def on_submit(self):
		refresh_fine_status(self.library_transaction)
		self.queue_receipt_email()

	def on_cancel(self):
		refresh_fine_status(self.library_transaction)

	def queue_receipt_email(self):
		"""Email the receipt from a background job, once the payment is committed.

		Rendering the PDF or a missing Email Account must never stop the money from being recorded.
		A failed job is written to the Error Log.
		"""
		if not frappe.db.get_single_value(DocTypes.SETTINGS, "send_fine_receipts"):
			return
		if not frappe.db.get_value(DocTypes.MEMBER, self.member, "email"):
			return
		frappe.enqueue(send_receipt_email, queue="short", enqueue_after_commit=True, payment=self.name)

	def get_receipt_details(self):
		"""Values for the "Library Fine Receipt" print format.

		The balance counts every submitted payment of this fine, not just this one, so a fine paid in
		parts never shows money as due after it has been settled. A draft or cancelled payment settles
		nothing.
		"""
		member = frappe.db.get_value(
			DocTypes.MEMBER, self.member, ["full_name", "email", "phone"], as_dict=True
		)
		paid, waived = flt(self.paid_amount), flt(self.waived_amount)
		other_paid, other_waived = get_settled(self.library_transaction, exclude=self.name)
		other = flt(other_paid + other_waived, 2)
		counted = paid + waived if self.docstatus == 1 else 0
		balance = max(0.0, flt(flt(self.fine_amount) - other - counted, 2))
		currency = frappe.db.get_default("currency")
		money = lambda value: fmt_money(value, currency=currency)

		return {
			"library_name": frappe.db.get_single_value(DocTypes.SETTINGS, "library_name"),
			"member": member,
			"book_title": frappe.db.get_value(DocTypes.BOOK, self.book, "title"),
			"payment_date": formatdate(self.payment_date),
			"printed_on": formatdate(nowdate()),
			"fine": money(self.fine_amount),
			"paid": money(paid),
			"waived": money(waived) if waived else None,
			"other_settled": money(other) if other else None,
			"balance": money(balance),
		}

	def get_transaction(self, lock=False):
		tx = frappe.db.get_value(
			DocTypes.TRANSACTION,
			self.library_transaction,
			["docstatus", "type", "member", "date", "fine_amount"],
			as_dict=True,
			for_update=lock,
		)
		if not tx:
			frappe.throw(_("Transaction {0} does not exist.").format(self.library_transaction))
		return tx

	def validate_amounts(self):
		paid, waived = flt(self.paid_amount), flt(self.waived_amount)

		if paid < 0 or waived < 0:
			frappe.throw(_("Paid and waived amounts cannot be negative."))
		if paid + waived <= 0:
			frappe.throw(_("Enter a paid amount or a waived amount greater than zero."))
		if paid > 0 and not self.payment_mode:
			frappe.throw(_("Payment Mode is required when an amount is paid."))

		already_paid, already_waived = get_settled(self.library_transaction, exclude=self.name)
		settled = flt(already_paid + already_waived, 2)
		if flt(settled + paid + waived, 2) > flt(self.fine_amount, 2):
			frappe.throw(
				_("Total settled amount ({0}) cannot exceed the fine amount ({1}). Already settled: {2}.").format(
					flt(settled + paid + waived, 2), flt(self.fine_amount, 2), settled
				)
			)


def send_receipt_email(payment):
	"""Background job: mail the PDF of the DocType's default print format to the member."""
	doc = frappe.get_doc(DocTypes.FINE_PAYMENT, payment)
	if doc.docstatus != 1:
		# cancelled before the job ran
		return

	settings = frappe.get_single(DocTypes.SETTINGS)
	full_name, email = frappe.db.get_value(DocTypes.MEMBER, doc.member, ["full_name", "email"])
	frappe.sendmail(
		recipients=[email],
		subject=f"{settings.receipt_subject} - {doc.name}",
		template="fine_receipt",
		args={
			"full_name": full_name,
			"message": settings.receipt_message,
			"library_name": settings.library_name,
		},
		attachments=[
			frappe.attach_print(
				doc.doctype, doc.name, print_format=doc.meta.default_print_format, doc=doc
			)
		],
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)


@frappe.whitelist()
def get_fine_details(library_transaction):
	"""Member, fine and the part of the fine still unsettled, to prefill a new payment."""
	frappe.has_permission(DocTypes.TRANSACTION, "read", doc=library_transaction, throw=True)
	member, fine = frappe.db.get_value(DocTypes.TRANSACTION, library_transaction, ["member", "fine_amount"])
	paid, waived = get_settled(library_transaction)
	return {
		"member": member,
		"fine_amount": flt(fine),
		"remaining": max(0.0, flt(flt(fine) - paid - waived, 2)),
	}


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_unsettled_transactions(doctype, txt, searchfield, start, page_len, filters):
	"""Link search: submitted Returns of the member whose fine is Unpaid or Partially Paid."""
	member = (filters or {}).get("member") or ""
	return frappe.db.sql(
		f"""
		SELECT t.name, t.book, t.fine_status
		FROM {Tables.TRANSACTION} t
		WHERE t.docstatus = 1
			AND t.type = %(return_type)s
			AND t.fine_status IN %(open_statuses)s
			AND (%(member)s = '' OR t.member = %(member)s)
			AND (t.name LIKE %(txt)s OR t.book LIKE %(txt)s)
		ORDER BY t.date DESC, t.creation DESC
		LIMIT %(start)s, %(page_len)s
		""",
		{
			"member": member,
			"txt": f"%{txt}%",
			"start": start,
			"page_len": page_len,
			"return_type": TxType.RETURN,
			"open_statuses": (FineStatus.UNPAID, FineStatus.PARTIALLY_PAID),
		},
	)

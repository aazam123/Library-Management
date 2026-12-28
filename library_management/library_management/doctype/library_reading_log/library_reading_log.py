import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime, time_diff_in_seconds

from library_management.constants import DocTypes, ReadingLogStatus


class LibraryReadingLog(Document):
	def validate(self):
		if not self.check_in:
			self.check_in = now_datetime()

		if not self.check_out:
			self.validate_no_open_session()
			self.hours_spent = 0
			self.status = ReadingLogStatus.CHECKED_IN
			return

		if get_datetime(self.check_out) < get_datetime(self.check_in):
			frappe.throw(_("Check Out time cannot be before Check In time."))
		self.hours_spent = flt(time_diff_in_seconds(self.check_out, self.check_in) / 3600, 2)
		self.status = ReadingLogStatus.CHECKED_OUT

	def validate_no_open_session(self):
		# Lock the member so two simultaneous check-ins cannot both pass
		frappe.db.get_value(DocTypes.MEMBER, self.library_member, "name", for_update=True)
		open_log = frappe.db.get_value(
			DocTypes.READING_LOG,
			{
				"library_member": self.library_member,
				"status": ReadingLogStatus.CHECKED_IN,
				"name": ("!=", self.name),
			},
			"name",
			for_update=True,
		)
		if open_log:
			frappe.throw(
				_("Member {0} already has an active check-in ({1}).").format(self.library_member, open_log)
			)

	@frappe.whitelist()
	def check_out_now(self):
		"""Uses the server clock: check_in is stored in site time, the browser may be in another timezone."""
		if self.check_out:
			frappe.throw(_("{0} is already checked out.").format(self.name))
		self.check_out = now_datetime()
		self.save()


@frappe.whitelist()
def get_member_fine_waivers(library_member):
	# get_list applies the caller's permissions, so portal members cannot read others' waivers
	waivers = frappe.get_list(
		DocTypes.FINE_WAIVER,
		filters={"library_member": library_member, "docstatus": 1},
		fields=["name", "waiver_date", "transaction", "waived_amount", "reason", "status"],
		order_by="waiver_date desc",
		limit_page_length=0,
	)
	return {
		"doctype": DocTypes.FINE_WAIVER,
		"total_waived": sum(flt(w.waived_amount) for w in waivers),
		"count": len(waivers),
		"waivers": waivers,
	}

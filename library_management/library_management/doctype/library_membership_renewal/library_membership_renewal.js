frappe.ui.form.on("Library Membership Renewal", {
	async member(frm) {
		const member = frm.doc.member;
		if (!member) return;
		const { message } = await frappe.call({
			method: "library_management.library_management.doctype.library_membership_renewal.library_membership_renewal.get_renewal_defaults",
			args: { member },
		});
		// The member may have been changed again while the request was running
		if (message && frm.doc.member === member) await frm.set_value(message);
	},

	validate(frm) {
		// The server works out both links on every save. Amending copies the old ones, and Frappe
		// refuses to save a link to a cancelled membership.
		frm.doc.previous_membership = null;
		frm.doc.new_membership = null;
	},
});

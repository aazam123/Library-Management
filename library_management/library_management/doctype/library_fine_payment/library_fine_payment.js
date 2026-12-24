frappe.ui.form.on("Library Fine Payment", {
	setup(frm) {
		frm.set_query("library_transaction", () => ({
			query: "library_management.library_management.doctype.library_fine_payment.library_fine_payment.get_unsettled_transactions",
			filters: { member: frm.doc.member || "" },
		}));
	},

	member(frm) {
		// A transaction of the previous member must not stay selected
		frm.set_value("library_transaction", null);
		// Link fields cache results per search term only, not per filter
		const control = frm.fields_dict.library_transaction;
		if (control && control.$input) control.$input.cache = {};
	},

	library_transaction(frm) {
		if (!frm.doc.library_transaction) return;
		frappe.call({
			method: "library_management.library_management.doctype.library_fine_payment.library_fine_payment.get_fine_details",
			args: { library_transaction: frm.doc.library_transaction },
			callback({ message }) {
				if (!message) return;
				frm.set_value("member", message.member);
				frm.set_value("fine_amount", message.fine_amount);
				// Default to settling whatever is still due; edit for a partial payment or a waiver
				frm.set_value("paid_amount", message.remaining);
				frm.set_value("waived_amount", 0);
			},
		});
	},
});

// Same fine lookups as Library Fine Payment: both settle the unsettled part of a Return's fine
const FINE_METHODS =
	"library_management.library_management.doctype.library_fine_payment.library_fine_payment";

frappe.ui.form.on("Library Fine Waiver", {
	setup(frm) {
		frm.set_query("transaction", () => ({
			query: `${FINE_METHODS}.get_unsettled_transactions`,
			filters: { member: frm.doc.library_member || "" },
		}));
	},

	refresh(frm) {
		// A saved waiver's transaction belongs to its member; the form object is reused between documents
		frm.transaction_member = frm.doc.library_member;
	},

	library_member(frm) {
		// Link fields cache results per search term only, not per filter
		const control = frm.fields_dict.transaction;
		if (control && control.$input) control.$input.cache = {};
		// A transaction of the previous member must not stay selected
		if (frm.doc.transaction && frm.doc.library_member !== frm.transaction_member) {
			frm.set_value("transaction", null);
		}
	},

	async transaction(frm) {
		const transaction = frm.doc.transaction;
		if (!transaction) return;
		const fine = await frappe.xcall(`${FINE_METHODS}.get_fine_details`, {
			library_transaction: transaction,
		});
		// The transaction may have been changed again while the request was running
		if (!fine || frm.doc.transaction !== transaction) return;
		frm.transaction_member = fine.member;
		// Default to waiving whatever is still due; lower it for a partial waiver
		await frm.set_value({ library_member: fine.member, waived_amount: fine.remaining });
	},
});

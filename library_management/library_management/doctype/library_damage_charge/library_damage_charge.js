frappe.ui.form.on("Library Damage Charge", {
	validate(frm) {
		// Set by the server on submit. Amending copies the old link, and Frappe refuses to save a link to
		// a cancelled Stock Entry.
		frm.doc.stock_entry = null;
	},
});

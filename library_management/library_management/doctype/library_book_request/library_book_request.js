frappe.ui.form.on("Library Book Request", {
	refresh(frm) {
		// Set by the server while the request is open, see LibraryBookRequest.onload
		const entry = frm.doc.__onload?.stock_entry;
		if (!entry) return;

		frm.add_custom_button(__("Create Stock Entry"), () => {
			if (!frm.doc.linked_book) {
				frappe.msgprint(__("Please link a Book first."));
				return;
			}
			frappe.new_doc(entry.doctype, { ...entry.values, book: frm.doc.linked_book });
		});
	},
});

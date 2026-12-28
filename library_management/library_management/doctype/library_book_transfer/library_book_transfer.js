frappe.ui.form.on("Library Book Transfer", {
	async book(frm) {
		const book = frm.doc.book;
		const location = book
			? await frappe.xcall(
					"library_management.library_management.doctype.library_book_transfer.library_book_transfer.get_source_location",
					{ book }
			  )
			: null;
		// The book may have been changed again while the request was running
		if (frm.doc.book === book) frm.set_value("source_location", location);
	},
});

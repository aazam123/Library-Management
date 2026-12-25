// Book status a book must have for each transaction type (an Issue needs a book on the shelf,
// a Return needs a book that is out). It is defined once in library_management/constants.py and
// fetched from the server, not repeated here.
frappe.ui.form.on("Library Transaction", {
	setup(frm) {
		frm.book_status_by_type = {};
		frappe.xcall(
			"library_management.library_management.doctype.library_transaction.library_transaction.get_book_status_by_type"
		).then((map) => (frm.book_status_by_type = map || {}));

		// The query callback runs each time the link dropdown opens, so it always sees the current type
		frm.set_query("book", () => {
			const status = frm.book_status_by_type[frm.doc.type];
			return status ? { filters: { status } } : {};
		});
	},

	onload(frm) {
		// Cancelling an Issue reopens the reservation it fulfilled, so "Cancel All" must not cancel it
		frm.ignore_doctypes_on_cancel_all = frm.doc.__onload?.keep_on_cancel_all || [];
	},

	type(frm) {
		// Clear the old selection so a book of the wrong status is not left behind
		frm.set_value("book", null);
		// Link fields cache results per search term only, not per filter,
		// so drop the cache or the previous type's books reappear in the dropdown
		const control = frm.fields_dict.book;
		if (control && control.$input) control.$input.cache = {};
	},
});

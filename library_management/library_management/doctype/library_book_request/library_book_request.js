frappe.ui.form.on("Library Book Request", {
	refresh(frm) {
		if (frm.doc.docstatus === 1 && frm.doc.status !== "Received" && frm.doc.status !== "Rejected") {
			frm.add_custom_button(__("Create Stock Entry"), () => {
				if (!frm.doc.linked_book) {
					frappe.msgprint(__("Please link a Book first."));
					return;
				}
				frappe.new_doc("Library Stock Entry", {
					book: frm.doc.linked_book,
					entry_type: "Purchase",
					quantity: frm.doc.quantity,
					remarks: `Against Book Request ${frm.doc.name}`,
				});
			});
		}
	},
});
frappe.ui.form.on("Library Reading Log", {
	refresh(frm) {
		if (!frm.is_new() && !frm.doc.check_out) {
			// Server clock: the browser may be in another timezone
			frm.add_custom_button(__("Check Out Now"), () =>
				frm.call("check_out_now").then(() => frm.reload_doc())
			);
		}
		load_fine_waivers(frm);
	},

	library_member: load_fine_waivers,
});

function load_fine_waivers(frm) {
	const wrapper = frm.get_field("waiver_history_html").$wrapper.empty();
	const member = frm.doc.library_member;
	if (!member) return;

	frappe
		.xcall(
			"library_management.library_management.doctype.library_reading_log.library_reading_log.get_member_fine_waivers",
			{ library_member: member }
		)
		.then((data) => {
			// The member may have changed while the request was running
			if (frm.doc.library_member === member) wrapper.html(waiver_history(data));
		});
}

function waiver_history({ doctype, waivers, count, total_waived }) {
	if (!count) {
		return `<p class="text-muted">${__("No fine waivers found for this member.")}</p>`;
	}

	const rows = waivers
		.map(
			(w) => `<tr>
				<td>${frappe.utils.get_form_link(doctype, w.name, true)}</td>
				<td>${frappe.datetime.str_to_user(w.waiver_date)}</td>
				<td>${w.transaction}</td>
				<td>${format_currency(w.waived_amount)}</td>
				<td>${__(w.reason)}</td>
				<td>${__(w.status)}</td>
			</tr>`
		)
		.join("");
	const headings = ["Waiver ID", "Date", "Transaction", "Waived Amount", "Reason", "Status"]
		.map((label) => `<th>${__(label)}</th>`)
		.join("");

	return `<p>${__("Waivers")}: <b>${count}</b> &middot; ${__("Total Waived")}: <b>${format_currency(total_waived)}</b></p>
		<table class="table table-bordered table-sm">
			<thead><tr>${headings}</tr></thead>
			<tbody>${rows}</tbody>
		</table>`;
}

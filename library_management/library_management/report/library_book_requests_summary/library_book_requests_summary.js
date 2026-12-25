// Statuses come from the Library Book Request DocType; colours from report_config.json.
frappe.query_reports["Library Book Requests Summary"] = {
	async onload(report) {
		const config = await frappe.xcall(
			"library_management.library_management.report.library_book_requests_summary.library_book_requests_summary.get_report_config"
		);
		report.report_config = config;

		const status = report.get_filter("status");
		status.df.options = ["", ...config.statuses];
		status.refresh();

		const member = report.get_filter("requested_by");
		member.df.options = config.member_doctype;
		member.refresh();
	},

	filters: [
		{ fieldname: "status", label: __("Status"), fieldtype: "Select" },
		{ fieldname: "requested_by", label: __("Requested By"), fieldtype: "Link" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status") {
			const pill = frappe.query_report?.report_config?.status_colors[data?.status];
			if (pill) value = `<span class="indicator-pill ${pill}">${value}</span>`;
		}
		return value;
	},
};

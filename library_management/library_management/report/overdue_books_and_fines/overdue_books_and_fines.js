// Mode list and status colours live in report_config.json and are served by get_report_config,
// so they are defined once next to the report code instead of being repeated here.
frappe.query_reports["Overdue Books and Fines"] = {
	async onload(report) {
		const config = await frappe.xcall(
			"library_management.library_management.report.overdue_books_and_fines.overdue_books_and_fines.get_report_config"
		);
		report.report_config = config;

		const member = report.get_filter("member");
		member.df.options = config.member_doctype;
		member.refresh();

		const mode = report.get_filter("report_mode");
		mode.df.options = config.report_modes;
		mode.refresh();
		if (!mode.get_value()) mode.set_value(config.report_modes[0]);
	},

	filters: [
		{
			fieldname: "report_mode",
			label: __("Report Mode"),
			fieldtype: "Select",
		},
		{
			fieldname: "member",
			label: __("Member"),
			fieldtype: "Link",
		},
		{
			fieldname: "as_on_date",
			label: __("As On Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status") {
			const colors = frappe.query_report?.report_config?.status_colors || {};
			const pill = colors[data?.status];
			if (pill) value = `<span class="indicator-pill ${pill}">${value}</span>`;
		}
		return value;
	},
};

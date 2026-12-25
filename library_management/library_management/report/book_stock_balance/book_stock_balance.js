// Book statuses come from the Book DocType; thresholds and colours from report_config.json.
frappe.query_reports["Book Stock Balance"] = {
	async onload(report) {
		const config = await frappe.xcall(
			"library_management.library_management.report.book_stock_balance.book_stock_balance.get_report_config"
		);
		report.report_config = config;

		const book = report.get_filter("book");
		book.df.options = config.book_doctype;
		book.refresh();

		const status = report.get_filter("status");
		status.df.options = ["", ...config.statuses];
		status.refresh();
	},

	filters: [
		{ fieldname: "book", label: __("Book"), fieldtype: "Link" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select" },
		{ fieldname: "only_low_stock", label: __("Only Zero Usable Copies"), fieldtype: "Check", default: 0 },
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		const config = frappe.query_report?.report_config;
		if (column.fieldname !== "usable_copies" || !data || !config) return value;

		let level;
		if (data.usable_copies <= 0) level = "out_of_stock";
		else if (data.usable_copies <= config.low_stock_at) level = "low_stock";
		return level ? `<span class="indicator-pill ${config.indicators[level]}">${value}</span>` : value;
	},
};

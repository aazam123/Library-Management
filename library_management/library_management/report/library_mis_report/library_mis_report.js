// Modules and their colours come from the server, see get_report_config.
frappe.query_reports["Library MIS Report"] = {
	async onload(report) {
		const config = await frappe.xcall(
			"library_management.library_management.report.library_mis_report.library_mis_report.get_report_config"
		);
		report.report_config = config;

		const module = report.get_filter("module");
		module.df.options = [
			{ value: "", label: __("All Modules") },
			...config.modules.map((name) => ({ value: name, label: __(name) })),
		];
		module.refresh();
	},

	filters: [
		{ fieldname: "module", label: __("Module"), fieldtype: "Select" },
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
	],

	formatter(value, row, column, data, default_formatter) {
		if (["value", "previous", "change"].includes(column.fieldname)) {
			if (value === null || value === undefined) return "";
			// Each row has its own unit
			if (column.fieldname !== "change") return frappe.format(value, { fieldtype: data.fieldtype });
			// Only the direction: whether more is good depends on the row (books issued, copies lost)
			const colors = frappe.query_report?.report_config?.change_colors || {};
			const color = (value > 0 ? colors.up : value < 0 ? colors.down : colors.none) || "";
			return `<div class="text-right"><span class="indicator-pill ${color}">${value > 0 ? "+" : ""}${value}%</span></div>`;
		}

		value = default_formatter(value, row, column, data);
		if (column.fieldname === "module") {
			const color = frappe.query_report?.report_config?.colors[data?.workspace] || "gray";
			value = `<span class="indicator-pill ${color}">${value}</span>`;
		}
		return value;
	},
};

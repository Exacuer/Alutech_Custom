frappe.query_reports["Sale Vs Salary Ratio"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("From Month"),
			fieldtype: "Date",
			reqd: 1,
			default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[1],
		},
		{
			fieldname: "to_date",
			label: __("To Month"),
			fieldtype: "Date",
			reqd: 1,
			default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today(), true)[2],
		},
		{
			fieldname: "target_ratio",
			label: __("Default Target %"),
			fieldtype: "Percent",
			default: 30,
			description: __("Used when the Salary Ratio entry has no Target %"),
		},
	],

	onload(report) {
		// Show filter names above the inputs (Frappe shows them only as placeholders)
		report.filters.forEach((f) => {
			if (f.df.fieldtype === "Check" || $(f.wrapper).find(".svsr-filter-label").length) return;
			$(f.wrapper)
				.css("margin-top", "18px")
				.prepend(
					`<div class="svsr-filter-label text-muted small" style="position:absolute; top:-18px; left:15px; white-space:nowrap;">${__(f.df.label)}</div>`
				);
			$(f.wrapper).css("position", "relative");
		});
	},

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "ratio" && data.sale && data.salary) {
			const color = data.ratio > data.target ? "var(--red-500)" : "var(--green-500)";
			value = `<span style="color: ${color}">${value}</span>`;
		}
		if (data && data.is_total_row) {
			value = `<b>${value}</b>`;
		}
		return value;
	},
};

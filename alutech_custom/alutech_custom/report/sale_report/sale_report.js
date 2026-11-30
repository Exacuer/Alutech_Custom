const SALE_REPORT_MONTHS = [
	"January", "February", "March", "April", "May", "June",
	"July", "August", "September", "October", "November", "December",
];

frappe.query_reports["Sale Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "fiscal_year",
			label: __("Fiscal Year"),
			fieldtype: "Link",
			options: "Fiscal Year",
			reqd: 1,
			default: erpnext.utils.get_fiscal_year(frappe.datetime.get_today()),
		},
		{
			fieldname: "month",
			label: __("Month"),
			fieldtype: "Select",
			options: SALE_REPORT_MONTHS,
			reqd: 1,
			default: SALE_REPORT_MONTHS[new Date().getMonth()],
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
			get_query: () => ({ filters: { is_sales_item: 1 } }),
		},
		{
			fieldname: "based_on",
			label: __("Schedule Based On"),
			fieldtype: "Select",
			options: ["Delivery Date", "Order Date"],
			default: "Delivery Date",
		},
	],

	onload(report) {
		// Show filter names above the inputs (Frappe shows them only as placeholders)
		report.filters.forEach((f) => {
			if (f.df.fieldtype === "Check" || $(f.wrapper).find(".sr-filter-label").length) return;
			$(f.wrapper)
				.css({ position: "relative", "margin-top": "18px" })
				.prepend(
					`<div class="sr-filter-label text-muted small" style="position:absolute; top:-18px; left:15px; white-space:nowrap;">${__(f.df.label)}</div>`
				);
		});
	},

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (data.is_subtotal) {
			return `<b style="background: #FFC000; display:block; padding: 0 4px;">${value}</b>`;
		}
		if (data.is_total_row) {
			return `<b>${value}</b>`;
		}
		if (["total_amount", "customer_name", "item_name", "schedule"].includes(column.fieldname)) {
			return `<b>${value}</b>`;
		}
		return value;
	},
};

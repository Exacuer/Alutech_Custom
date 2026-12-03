const RM_MIS_MONTHS = [
	"January", "February", "March", "April", "May", "June",
	"July", "August", "September", "October", "November", "December",
];

frappe.query_reports["RM Requirement MIS"] = {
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
			options: ["", ...RM_MIS_MONTHS],
			default: RM_MIS_MONTHS[new Date().getMonth()],
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "sales_order",
			label: __("Sales Order"),
			fieldtype: "Link",
			options: "Sales Order",
			get_query: () => {
				const customer = frappe.query_report.get_filter_value("customer");
				return { filters: { docstatus: 1, ...(customer ? { customer } : {}) } };
			},
			on_change: () => {
				const so = frappe.query_report.get_filter_value("sales_order");
				frappe.query_report._so_items = null;
				if (so) {
					frappe.db
						.get_list("Sales Order Item", {
							filters: { parent: so },
							fields: ["item_code"],
							parent_doctype: "Sales Order",
							limit: 0,
						})
						.then((r) => (frappe.query_report._so_items = r.map((d) => d.item_code)));
				}
				frappe.query_report.refresh();
			},
		},
		{
			fieldname: "item_code",
			label: __("SO Item"),
			fieldtype: "Link",
			options: "Item",
			get_query: () => {
				const items = frappe.query_report._so_items;
				return { filters: { is_sales_item: 1, ...(items ? { name: ["in", items] } : {}) } };
			},
		},
		{
			fieldname: "based_on",
			label: __("Schedule Based On"),
			fieldtype: "Select",
			options: ["", "Delivery Date", "Order Date"],
			default: "Delivery Date",
		},
		{
			fieldname: "rm_item_group",
			label: __("RM Item Group"),
			fieldtype: "Link",
			options: "Item Group",
			default: "Raw Material",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.is_total_row) {
			return `<b>${value}</b>`;
		}
		if (column.fieldname === "balance_rm" && data && data.balance_rm < 0) {
			value = `<span style="color: var(--red-500)">${value}</span>`;
		}
		return value;
	},
};

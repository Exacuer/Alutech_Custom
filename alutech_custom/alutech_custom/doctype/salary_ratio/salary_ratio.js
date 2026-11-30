// Copyright (c) 2026, Parag and contributors
// For license information, please see license.txt

frappe.ui.form.on("Salary Ratio", {
	setup(frm) {
		if (frm.is_new() && !frm.doc.fiscal_year) {
			frm.set_value("fiscal_year", erpnext.utils.get_fiscal_year(frappe.datetime.get_today()));
		}
	},
});

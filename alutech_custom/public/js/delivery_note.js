// Alutech: live item weight calculation on Delivery Note Item.
// total_weight (Total Dispatch Weight per Order) = weight_per_unit * qty
// custom_total_casting_weight                   = custom_casting_weight * qty
// Server-side validate (alutech_custom.events.item_weight) is the source of truth.
(() => {
	const CHILD = "Delivery Note Item";

	const calc_row = (row) => {
		row.total_weight = flt(flt(row.weight_per_unit) * flt(row.qty), precision("total_weight", row));
		row.custom_total_casting_weight = flt(
			flt(row.custom_casting_weight) * flt(row.qty),
			precision("custom_total_casting_weight", row)
		);
	};

	const recalc = (frm, cdt, cdn) => {
		const rows = cdn ? [locals[cdt][cdn]] : frm.doc.items || [];
		rows.forEach(calc_row);
		frm.doc.total_net_weight = (frm.doc.items || []).reduce((s, r) => s + flt(r.total_weight), 0);
		frm.refresh_field("items");
		frm.refresh_field("total_net_weight");
	};

	// Core ERPNext recalculates total_weight from stock_qty on qty/uom change,
	// sometimes after a server round trip; re-apply ours once requests settle.
	const recalc_deferred = (frm, cdt, cdn) => {
		recalc(frm, cdt, cdn);
		frappe.after_ajax(() => locals[cdt] && locals[cdt][cdn] && recalc(frm, cdt, cdn));
	};

	frappe.ui.form.on(CHILD, {
		qty: recalc_deferred,
		uom: recalc_deferred,
		conversion_factor: recalc_deferred,
		item_code: recalc_deferred,
		weight_per_unit: recalc_deferred,
		custom_casting_weight: recalc_deferred,
		items_add: recalc_deferred,
		items_remove: (frm) => recalc(frm),
	});

	frappe.ui.form.on("Delivery Note", {
		validate: (frm) => recalc(frm),
	});
})();

import frappe
from frappe.utils import flt

# RM weight + 6% melting loss
MELTING_LOSS_FACTOR = 1.06


def set_item_weights(doc, method=None):
	"""Per row: total_weight = weight_per_unit * qty, total casting = casting weight * qty,
	melting loss (Sales Order Item, hidden) = total casting * 1.06.

	Runs after the core validate (which computes total_weight from stock_qty),
	so this is the authoritative value for UI, API and imports alike.
	"""
	for row in doc.get("items"):
		row.total_weight = flt(
			flt(row.weight_per_unit) * flt(row.qty), row.precision("total_weight")
		)
		if row.meta.has_field("custom_total_casting_weight"):
			row.custom_total_casting_weight = flt(
				flt(row.get("custom_casting_weight")) * flt(row.qty),
				row.precision("custom_total_casting_weight"),
			)
		if row.meta.has_field("custom_melting_loss"):
			row.custom_melting_loss = flt(
				flt(row.custom_total_casting_weight) * MELTING_LOSS_FACTOR,
				row.precision("custom_melting_loss"),
			)

	if doc.meta.has_field("total_net_weight"):
		doc.total_net_weight = sum(flt(row.total_weight) for row in doc.get("items"))

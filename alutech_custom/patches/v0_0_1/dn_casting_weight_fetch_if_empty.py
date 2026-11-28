"""Keep the casting weight mapped from the Sales Order on Delivery Note Item.

`Delivery Note Item.custom_casting_weight` fetches from `item_code.custom_casting_weight`.
Without `fetch_if_empty`, Frappe re-fetches it on every save and overwrites the value
mapped from the Sales Order Item. Idempotent.
"""

import frappe

CF = "Delivery Note Item-custom_casting_weight"


def execute():
	if not frappe.db.exists("Custom Field", CF):
		return
	if not frappe.db.get_value("Custom Field", CF, "fetch_if_empty"):
		frappe.db.set_value("Custom Field", CF, "fetch_if_empty", 1)
		frappe.clear_cache(doctype="Delivery Note Item")

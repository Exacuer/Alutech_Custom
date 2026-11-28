"""Casting Weight (kg, e.g. 0.279) and Conversion Amount (e.g. 38.16) were Int, which
truncates the decimals the RM Requirement MIS depends on. Lossless Int -> Float/Currency.
Idempotent.
"""

from alutech_custom.patches.v0_0_1.setup_item_weight_fields import convert_custom_field

FIELDS = [
	("Item", "custom_casting_weight", "Float"),
	("Sales Order Item", "custom_casting_weight", "Float"),
	("Delivery Note Item", "custom_casting_weight", "Float"),
	("Sales Order Item", "custom_conversion_amount", "Currency"),
	("Delivery Note Item", "custom_conversion_amount", "Currency"),
]


def execute():
	for dt, fieldname, fieldtype in FIELDS:
		convert_custom_field(dt, fieldname, fieldtype)

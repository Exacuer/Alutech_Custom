"""Item weight fields on Sales Order Item / Delivery Note Item.

- Relabels the standard weight fields (label only, fieldnames unchanged).
- Converts the existing `custom_total_casting_weight` custom field to Float,
  cleaning any non-numeric values first if the column is text-like.

Idempotent: re-running finds the labels/fieldtype already set and does nothing.
"""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

DOCTYPES = ("Sales Order Item", "Delivery Note Item")
FIELDNAME = "custom_total_casting_weight"

LABELS = {
	"weight_per_unit": "Dispatch Weight Per Unit",
	"total_weight": "Total Dispatch Weight per Order",
}

TEXT_COLUMN_TYPES = {"varchar", "char", "text", "tinytext", "mediumtext", "longtext"}
NUMERIC_REGEX = r"^[[:space:]]*-?[0-9]+(\.[0-9]+)?[[:space:]]*$"


def execute():
	for dt in DOCTYPES:
		set_labels(dt)
		convert_total_casting_weight(dt)


def set_labels(dt):
	for fieldname, label in LABELS.items():
		current = frappe.db.get_value(
			"Property Setter",
			{"doc_type": dt, "field_name": fieldname, "property": "label"},
			"value",
		)
		if current != label:
			make_property_setter(dt, fieldname, "label", label, "Data", validate_fields_for_doctype=False)


def convert_total_casting_weight(dt):
	convert_custom_field(dt, FIELDNAME, "Float")


def convert_custom_field(dt, FIELDNAME, target_fieldtype="Float"):
	"""Safely convert a numeric/text custom field to Float/Currency (idempotent)."""
	cf_name = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": FIELDNAME})
	if not cf_name:
		print(f"[{dt}] {FIELDNAME} custom field not found, skipping")
		return

	table = f"tab{dt}"
	column_type = frappe.db.sql(
		"""select data_type from information_schema.columns
		where table_schema = database() and table_name = %s and column_name = %s""",
		(table, FIELDNAME),
	)
	column_type = (column_type[0][0] or "").lower() if column_type else None

	if column_type in TEXT_COLUMN_TYPES:
		bad_rows = frappe.db.sql(
			f"""select name, parent, `{FIELDNAME}` from `{table}`
			where `{FIELDNAME}` is not null and trim(`{FIELDNAME}`) != ''
			and `{FIELDNAME}` not regexp %s""",
			(NUMERIC_REGEX,),
			as_dict=True,
		)
		if bad_rows:
			print(f"[{dt}] {len(bad_rows)} row(s) with non-numeric {FIELDNAME} set to 0:")
			for r in bad_rows:
				print(f"    {r.name} (parent {r.parent}): {r[FIELDNAME]!r}")

		frappe.db.sql(
			f"""update `{table}` set `{FIELDNAME}` = '0'
			where `{FIELDNAME}` is null or trim(`{FIELDNAME}`) = '' or `{FIELDNAME}` not regexp %s""",
			(NUMERIC_REGEX,),
		)
		frappe.db.sql(f"update `{table}` set `{FIELDNAME}` = trim(`{FIELDNAME}`)")

	old_fieldtype = frappe.db.get_value("Custom Field", cf_name, "fieldtype")
	if old_fieldtype == target_fieldtype and column_type == "decimal":
		print(f"[{dt}] {FIELDNAME} already {target_fieldtype}, nothing to do")
		return

	# Custom Field.validate() blocks Int/Data -> Float (different fieldtype groups),
	# so set it directly; data was already made numeric above and int -> decimal
	# is lossless.
	print(f"[{dt}] changing {FIELDNAME} fieldtype {old_fieldtype} -> {target_fieldtype} (column was {column_type})")
	frappe.db.set_value("Custom Field", cf_name, "fieldtype", target_fieldtype, update_modified=False)
	frappe.clear_cache(doctype=dt)
	frappe.db.updatedb(dt)  # alters the column to decimal(21,9)

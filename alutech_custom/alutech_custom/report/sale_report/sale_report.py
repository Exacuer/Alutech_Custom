# Sale Report - monthly, per customer & part. Replaces the "SALE REPORT" sheet of
# the monthly MIS Excel.
#
#   Schedule              : Sales Order qty            (MIS Summary "Schedule")
#   Dispatch Qty          : Delivery Note qty          (MIS Summary "MTD Dispatch")
#   Sale Rate             : DN net rate (SO rate when nothing dispatched)
#   Total Amount          : Dispatch Qty x Sale Rate   (Excel G = E*F)
#   Value Addition Rate   : custom_conversion_amount of SO item (DN item fallback)
#   Value Addition Amount : Dispatch Qty x VA Rate     (Excel I = H*E)
#   Invoice Value         : sum of the above rows      (Excel row 14)
#   Other sales           : Sales Invoice lines of non-stock items not billed against a
#                           DN (e.g. "die trial"); full amount is value addition (row 15)
#   TOTAL                 : Invoice Value + other sales (Excel row 16)
#
# Schedule / dispatch come from the same queries as "RM Requirement MIS", so both
# reports always agree.

import frappe
from frappe import _
from frappe.utils import flt

from alutech_custom.alutech_custom.report.rm_requirement_mis.rm_requirement_mis import (
	get_dn_data,
	get_period,
	get_so_data,
)

AMOUNT_FIELDS = ("total_amount", "value_addition_amount")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.fiscal_year or not filters.month:
		frappe.throw(_("Please select Fiscal Year and Month"))
	filters.from_date, filters.to_date = get_period(filters.fiscal_year, filters.month)

	rows = get_dispatch_rows(filters)
	data = list(rows)
	if rows:
		data.append(get_sum_row(rows, _("Invoice Value"), "is_subtotal"))

	other = get_other_sales(filters, start_sr=len(rows) + 1)
	data.extend(other)
	if data:
		data.append(get_sum_row(rows + other, _("TOTAL"), "is_total_row"))

	return get_columns(), data


def get_dispatch_rows(filters):
	so_data = get_so_data(filters)
	dn_data = get_dn_data(filters)

	rows = []
	for key in list(so_data) + [k for k in dn_data if k not in so_data]:
		so = so_data.get(key) or frappe._dict()
		dn = dn_data.get(key) or frappe._dict()
		info = so or dn

		schedule = flt(so.qty)
		disp_qty = flt(dn.qty)
		so_rate = flt(so.amount) / schedule if schedule else 0
		rate = flt(dn.rate) or so_rate
		va_rate = flt(dn.conversion_cost) or (flt(so.conversion_total) / schedule if schedule else 0)

		rows.append(
			frappe._dict(
				customer=info.customer,
				customer_name=info.customer_name,
				item_code=info.item_code,
				item_name=info.item_name,
				schedule=schedule,
				dispatch_qty=disp_qty,
				sale_rate=rate,
				total_amount=disp_qty * rate,
				value_addition_rate=va_rate,
				value_addition_amount=disp_qty * va_rate,
			)
		)

	rows.sort(key=lambda r: ((r.customer_name or "").lower(), r.item_name or ""))
	for i, r in enumerate(rows, 1):
		r.sr_no = i
	return rows


def get_other_sales(filters, start_sr):
	conditions = ""
	if filters.company:
		conditions += " and si.company = %(company)s"
	if filters.customer:
		conditions += " and si.customer = %(customer)s"
	if filters.item_code:
		conditions += " and sii.item_code = %(item_code)s"

	data = frappe.db.sql(
		f"""
		select si.customer, si.customer_name, sii.item_code, max(sii.item_name) as item_name,
			sum(sii.qty) as qty, sum(sii.base_net_amount) as amount
		from `tabSales Invoice` si
		join `tabSales Invoice Item` sii on sii.parent = si.name
		join `tabItem` i on i.name = sii.item_code
		where si.docstatus = 1 and si.is_return = 0
			and si.posting_date between %(from_date)s and %(to_date)s
			and i.is_stock_item = 0
			and ifnull(sii.delivery_note, '') = ''
			{conditions}
		group by si.customer, sii.item_code
		order by si.customer_name, item_name
		""",
		filters,
		as_dict=True,
	)

	rows = []
	for i, d in enumerate(data, start_sr):
		rate = flt(d.amount) / flt(d.qty) if flt(d.qty) else flt(d.amount)
		rows.append(
			frappe._dict(
				sr_no=i,
				customer=d.customer,
				customer_name=d.customer_name,
				item_code=d.item_code,
				item_name=d.item_name,
				schedule=0,
				dispatch_qty=flt(d.qty),
				sale_rate=rate,
				total_amount=flt(d.amount),
				value_addition_rate=rate,
				value_addition_amount=flt(d.amount),
				is_other=1,
			)
		)
	return rows


def get_sum_row(rows, label, flag):
	row = frappe._dict(customer_name=label)
	row[flag] = 1
	for f in AMOUNT_FIELDS:
		row[f] = sum(flt(r.get(f)) for r in rows)
	return row


def get_columns():
	return [
		{"label": _("Sr No"), "fieldname": "sr_no", "fieldtype": "Int", "width": 70},
		{"label": _("Customer"), "fieldname": "customer_name", "fieldtype": "Data", "width": 220},
		{"label": _("Part Name"), "fieldname": "item_name", "fieldtype": "Data", "width": 240},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 110},
		{"label": _("Schedule"), "fieldname": "schedule", "fieldtype": "Float", "precision": 0, "width": 100},
		{"label": _("Dispatch Qty"), "fieldname": "dispatch_qty", "fieldtype": "Float", "precision": 0, "width": 110},
		{"label": _("Sale Rate"), "fieldname": "sale_rate", "fieldtype": "Currency", "width": 110},
		{"label": _("Total Amount"), "fieldname": "total_amount", "fieldtype": "Currency", "width": 150},
		{"label": _("Value Addition Rate"), "fieldname": "value_addition_rate", "fieldtype": "Currency", "width": 150},
		{"label": _("Value Addition Amount"), "fieldname": "value_addition_amount", "fieldtype": "Currency", "width": 170},
	]

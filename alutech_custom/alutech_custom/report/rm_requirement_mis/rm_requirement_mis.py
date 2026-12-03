# RM Requirement MIS - monthly, per customer & item.
#
# Item-level columns come from Sales Orders (schedule) and Delivery Notes (dispatch).
# Customer-level RM columns (consumed / opening / received / balance) come from the
# customer's mapped warehouse(s) and are shown on the first row of each customer,
# like the merged cells in the "RM working sheet summary" Excel.

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate

from alutech_custom.events.item_weight import MELTING_LOSS_FACTOR

MONTHS = [
	"January", "February", "March", "April", "May", "June",
	"July", "August", "September", "October", "November", "December",
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.fiscal_year:
		frappe.throw(_("Please select Fiscal Year"))

	filters.from_date, filters.to_date = get_period(filters.fiscal_year, filters.month)

	rows = get_item_rows(filters)
	add_customer_rm(rows, filters)
	columns = get_columns()
	if rows:
		rows.append(get_total_row(rows, columns))
	return columns, rows


def get_total_row(rows, columns):
	# Built here (not via add_total_row) so per-unit / rate columns are not summed
	# in exports either.
	total = frappe._dict(customer_name=_("Total"), is_total_row=1)
	for c in columns:
		if c["fieldtype"] in ("Float", "Currency") and not c.get("disable_total"):
			total[c["fieldname"]] = sum(flt(r.get(c["fieldname"])) for r in rows)
	return total


def get_period(fiscal_year, month=None):
	start, end = frappe.db.get_value("Fiscal Year", fiscal_year, ["year_start_date", "year_end_date"])
	start = getdate(start)
	if not month:
		# No month selected: whole fiscal year.
		return start, getdate(end)
	month_no = MONTHS.index(month) + 1
	for i in range(12):
		d = add_months(start, i)
		if d.month == month_no:
			return get_first_day(d), get_last_day(d)
	frappe.throw(_("Month {0} is not in Fiscal Year {1}").format(month, fiscal_year))


# ---------------------------------------------------------------------------
# Item rows (SO + DN)
# ---------------------------------------------------------------------------


def get_item_rows(filters):
	so_data = get_so_data(filters)
	dn_data = get_dn_data(filters)

	rows = {}
	for key in list(so_data) + [k for k in dn_data if k not in so_data]:
		so = so_data.get(key) or frappe._dict()
		dn = dn_data.get(key) or frappe._dict()
		info = so or dn

		schedule_qty = flt(so.qty)
		disp_qty = flt(dn.qty)
		rm_weight = flt(so.total_casting_weight)

		rows[key] = frappe._dict(
			customer=info.customer,
			customer_name=info.customer_name,
			item_code=info.item_code,
			item_name=info.item_name,
			casting_weight=flt(so.casting_weight) or flt(dn.casting_weight),
			dispatch_weight_per_unit=flt(so.weight_per_unit) or flt(dn.weight_per_unit),
			monthly_schedule=schedule_qty,
			rm_weight=rm_weight,
			melting_loss=flt(so.melting_loss) or rm_weight * MELTING_LOSS_FACTOR,
			disp_qty=disp_qty,
			po_value=(flt(so.amount) / schedule_qty) if schedule_qty else flt(dn.rate),
			target_sale_value=flt(so.amount),
			actual_sale_value=flt(dn.amount),
			conversion_cost=(flt(so.conversion_total) / schedule_qty) if schedule_qty else flt(dn.conversion_cost),
			value_addition=flt(dn.value_addition),
			dispatch_weight=flt(dn.dispatch_weight),
		)

	return sorted(rows.values(), key=lambda r: ((r.customer_name or "").lower(), r.item_code))


def get_so_data(filters):
	if filters.based_on == "Order Date":
		date_cond = "so.transaction_date between %(from_date)s and %(to_date)s"
	elif filters.based_on == "Delivery Date":
		date_cond = "soi.delivery_date between %(from_date)s and %(to_date)s"
	else:
		# Blank: include the SO line if either its order date or delivery date is in the period.
		date_cond = """(so.transaction_date between %(from_date)s and %(to_date)s
			or soi.delivery_date between %(from_date)s and %(to_date)s)"""
	conditions, values = common_conditions(filters, "so", "soi")
	if filters.sales_order:
		conditions.append("so.name = %(sales_order)s")

	data = frappe.db.sql(
		f"""
		select so.customer, so.customer_name, soi.item_code, max(soi.item_name) as item_name,
			sum(soi.qty) as qty,
			sum(soi.base_net_amount) as amount,
			sum(ifnull(soi.custom_total_casting_weight, 0)) as total_casting_weight,
			sum(ifnull(soi.custom_melting_loss, 0)) as melting_loss,
			max(ifnull(soi.custom_casting_weight, 0)) as casting_weight,
			max(soi.weight_per_unit) as weight_per_unit,
			sum(ifnull(soi.custom_conversion_amount, 0) * soi.qty) as conversion_total
		from `tabSales Order` so
		join `tabSales Order Item` soi on soi.parent = so.name
		where so.docstatus = 1
			and {date_cond}
			{"and " + " and ".join(conditions) if conditions else ""}
		group by so.customer, soi.item_code
		""",
		{**filters, **values},
		as_dict=True,
	)
	return {(d.customer, d.item_code): d for d in data}


def get_dn_data(filters):
	conditions, values = common_conditions(filters, "dn", "dni")
	if filters.sales_order:
		conditions.append("dni.against_sales_order = %(sales_order)s")

	data = frappe.db.sql(
		f"""
		select dn.customer, dn.customer_name, dni.item_code, max(dni.item_name) as item_name,
			sum(dni.qty) as qty,
			sum(dni.base_net_amount) as amount,
			sum(dni.base_net_amount) / nullif(sum(dni.qty), 0) as rate,
			sum(dni.qty * dni.weight_per_unit) as dispatch_weight,
			max(dni.weight_per_unit) as weight_per_unit,
			max(ifnull(dni.custom_casting_weight, 0)) as casting_weight,
			sum(dni.qty * ifnull(nullif(soi.custom_conversion_amount, 0), ifnull(dni.custom_conversion_amount, 0)))
				as value_addition,
			max(ifnull(nullif(soi.custom_conversion_amount, 0), ifnull(dni.custom_conversion_amount, 0)))
				as conversion_cost
		from `tabDelivery Note` dn
		join `tabDelivery Note Item` dni on dni.parent = dn.name
		left join `tabSales Order Item` soi on soi.name = dni.so_detail
		where dn.docstatus = 1
			and dn.posting_date between %(from_date)s and %(to_date)s
			{"and " + " and ".join(conditions) if conditions else ""}
		group by dn.customer, dni.item_code
		""",
		{**filters, **values},
		as_dict=True,
	)
	return {(d.customer, d.item_code): d for d in data}


def common_conditions(filters, parent, child):
	conditions = []
	if filters.company:
		conditions.append(f"{parent}.company = %(company)s")
	if filters.customer:
		conditions.append(f"{parent}.customer = %(customer)s")
	if filters.item_code:
		conditions.append(f"{child}.item_code = %(item_code)s")
	return conditions, {}


# ---------------------------------------------------------------------------
# Customer-level RM (warehouse stock)
# ---------------------------------------------------------------------------


def add_customer_rm(rows, filters):
	customers = list(dict.fromkeys(r.customer for r in rows))

	# Show customers that only have RM movement (no SO/DN this month) unless the
	# user narrowed the report to a specific SO / item.
	if not (filters.sales_order or filters.item_code):
		for c in get_customers_with_warehouse(filters):
			if c.name not in customers:
				rows.append(frappe._dict(customer=c.name, customer_name=c.customer_name, _rm_only=True))
				customers.append(c.name)

	consumed = {}
	for r in rows:
		consumed[r.customer] = consumed.get(r.customer, 0) + flt(r.get("dispatch_weight"))

	seen = set()
	keep = []
	for r in rows:
		first = r.customer not in seen
		seen.add(r.customer)
		if first:
			warehouses = get_customer_warehouses(r.customer)
			opening = get_rm_opening(warehouses, filters)
			received = get_rm_received(warehouses, filters)
			total_consumed = consumed[r.customer]
			consumed_with_loss = total_consumed * MELTING_LOSS_FACTOR

			if r.pop("_rm_only", False) and not (opening or received):
				continue

			r.update(
				rm_warehouse=", ".join(warehouses),
				total_rm_consumed=total_consumed,
				rm_consumed_with_loss=consumed_with_loss,
				rm_opening_stock=opening,
				rm_received=received,
				balance_rm=opening + received - consumed_with_loss,
			)
		keep.append(r)

	rows[:] = sorted(keep, key=lambda r: ((r.customer_name or "").lower(), not r.get("rm_warehouse"), r.item_code or ""))


def get_customers_with_warehouse(filters):
	cond = "and c.name = %(customer)s" if filters.customer else ""
	return frappe.db.sql(
		f"""
		select c.name, c.customer_name from `tabCustomer` c
		where (ifnull(c.custom_warehouse, '') != ''
			or exists (select 1 from `tabWarehouse` w where w.customer = c.name)) {cond}
		""",
		filters,
		as_dict=True,
	)


def get_customer_warehouses(customer):
	"""Customer.custom_warehouse plus warehouses whose standard `customer` field is set,
	expanded to leaf warehouses if a group is mapped."""
	mapped = set(frappe.get_all("Warehouse", filters={"customer": customer}, pluck="name"))
	if cw := frappe.db.get_value("Customer", customer, "custom_warehouse"):
		mapped.add(cw)

	leaves = set()
	for wh in mapped:
		lft, rgt = frappe.db.get_value("Warehouse", wh, ["lft", "rgt"])
		leaves.update(
			frappe.get_all(
				"Warehouse",
				filters={"lft": [">=", lft], "rgt": ["<=", rgt], "is_group": 0},
				pluck="name",
			)
		)
	return sorted(leaves)


def rm_item_condition(filters, alias):
	if not filters.rm_item_group:
		return ""
	return f"""and {alias}.item_code in (
		select i.name from `tabItem` i join `tabItem Group` ig on ig.name = i.item_group
		join `tabItem Group` p on p.name = %(rm_item_group)s
		where ig.lft >= p.lft and ig.rgt <= p.rgt)"""


def get_rm_opening(warehouses, filters):
	if not warehouses:
		return 0.0
	return flt(
		frappe.db.sql(
			f"""
			select sum(sle.actual_qty) from `tabStock Ledger Entry` sle
			where sle.is_cancelled = 0 and sle.warehouse in %(warehouses)s
				and sle.posting_date < %(from_date)s
				{rm_item_condition(filters, "sle")}
			""",
			{**filters, "warehouses": warehouses},
		)[0][0]
	)


def get_rm_received(warehouses, filters):
	if not warehouses:
		return 0.0
	return flt(
		frappe.db.sql(
			f"""
			select sum(sed.transfer_qty) from `tabStock Entry` se
			join `tabStock Entry Detail` sed on sed.parent = se.name
			where se.docstatus = 1 and se.purpose = 'Material Receipt'
				and se.posting_date between %(from_date)s and %(to_date)s
				and sed.t_warehouse in %(warehouses)s
				{rm_item_condition(filters, "sed")}
			""",
			{**filters, "warehouses": warehouses},
		)[0][0]
	)


# ---------------------------------------------------------------------------


def get_columns():
	def col(label, fieldname, fieldtype="Float", width=120, options=None, no_total=False):
		c = {"label": _(label), "fieldname": fieldname, "fieldtype": fieldtype, "width": width}
		if options:
			c["options"] = options
		if no_total:
			c["disable_total"] = 1
		return c

	return [
		col("Customer Name", "customer_name", "Data", 200),
		col("Customer Code", "customer", "Link", 110, "Customer"),
		col("Part No", "item_code", "Link", 120, "Item"),
		col("Item Name", "item_name", "Data", 180),
		col("Casting Weight", "casting_weight", no_total=True),
		col("Dispatch Weight Per Unit", "dispatch_weight_per_unit", no_total=True),
		col("Monthly Schedule", "monthly_schedule"),
		col("RM Weight (Kg)", "rm_weight"),
		col("Melting Loss (6%)", "melting_loss"),
		col("Disp Qty", "disp_qty"),
		col("PO Value", "po_value", "Currency", no_total=True),
		col("Target Sale Value", "target_sale_value", "Currency", 140),
		col("Actual Sale Value", "actual_sale_value", "Currency", 140),
		col("Conversion Cost", "conversion_cost", "Currency", no_total=True),
		col("Value Addition", "value_addition", "Currency"),
		col("Dispatch Weight", "dispatch_weight"),
		col("Total RM Consumed", "total_rm_consumed", width=140),
		col("RM Consumed with 6% Melting Loss", "rm_consumed_with_loss", width=160),
		col("RM Opening Stock", "rm_opening_stock", width=140),
		col("RM Received", "rm_received"),
		col("Balance RM", "balance_rm"),
		col("RM Warehouse", "rm_warehouse", "Data", 200),
	]

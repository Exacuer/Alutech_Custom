# Sale Vs Salary Ratio - month-wise, replaces the "Sale Vs Salary ratio_PAI 2026"
# sheet of the monthly MIS Excel.
#
#   Head Count, Salary, Target : submitted "Salary Ratio" doc of that Fiscal Year + Month
#                                (Target falls back to the Target % filter)
#   Sale                       : Submitted Sales Orders, base net total (without tax), by order date
#   Ratio                      : Salary / Sale  (0 when there is no sale)
#
# Average row: only months that have BOTH salary and sale are averaged, and the
# average ratio is Avg Salary / Avg Sale. In the Excel, empty future months
# (ratio 0) pulled the average ratio down and Sale was averaged over a different
# set of months than Salary.

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_first_day, get_last_day, getdate

MONTHS = [
	"January", "February", "March", "April", "May", "June",
	"July", "August", "September", "October", "November", "December",
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)

	months = get_months(filters.from_date, filters.to_date)
	sales = get_sales(filters)
	salary_data = get_salary_ratio_data()
	default_target = flt(filters.target_ratio)

	rows = []
	for start, _end in months:
		key = (start.year, start.month)
		sr = salary_data.get(key) or frappe._dict()
		row_salary = flt(sr.salary)
		row_sale = flt(sales.get(key))
		rows.append(
			frappe._dict(
				month=start.strftime("%b-%y"),
				head_count=sr.head_count or 0,
				salary=row_salary,
				sale=row_sale,
				ratio=ratio(row_salary, row_sale),
				target=flt(sr.target_percent) or default_target,
				salary_ratio=sr.name,
			)
		)

	if rows:
		rows.append(get_average_row(rows))

	return get_columns(), rows, None, get_chart(rows)


def validate_filters(filters):
	if not filters.company:
		frappe.throw(_("Please select Company"))
	if not filters.from_date or not filters.to_date:
		frappe.throw(_("Please select From Date and To Date"))
	filters.from_date = get_first_day(filters.from_date)
	filters.to_date = get_last_day(filters.to_date)
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date cannot be after To Date"))


def get_months(from_date, to_date):
	months = []
	d = getdate(from_date)
	while d <= getdate(to_date):
		months.append((get_first_day(d), get_last_day(d)))
		d = add_months(d, 1)
	return months


def ratio(salary, sale):
	# Excel: =IF(ISERROR(C/D),0,C/D) -> shown as %
	return flt(salary) / flt(sale) * 100 if flt(sale) else 0


def get_sales(filters):
	data = frappe.db.sql(
		"""
		select year(transaction_date) as yr, month(transaction_date) as mn,
			sum(base_net_total) as amount
		from `tabSales Order`
		where docstatus = 1 and company = %(company)s
			and transaction_date between %(from_date)s and %(to_date)s
		group by yr, mn
		""",
		filters,
		as_dict=True,
	)
	return {(d.yr, d.mn): d.amount for d in data}


def get_salary_ratio_data():
	"""{(year, month): Salary Ratio row} - Fiscal Year + Month name -> calendar month."""
	fy_start = {
		d.name: getdate(d.year_start_date)
		for d in frappe.get_all("Fiscal Year", fields=["name", "year_start_date"])
	}
	data = {}
	for d in frappe.get_all(
		"Salary Ratio",
		filters={"docstatus": 1},
		fields=["name", "fiscal_year", "month", "head_count", "salary", "target_percent"],
	):
		start = fy_start.get(d.fiscal_year)
		if not start or d.month not in MONTHS:
			continue
		month_no = MONTHS.index(d.month) + 1
		# months before the FY start month fall in the next calendar year
		year = start.year if month_no >= start.month else start.year + 1
		data[(year, month_no)] = d
	return data


def get_average_row(rows):
	valid = [r for r in rows if r.salary and r.sale]
	n = len(valid) or 1
	avg_salary = sum(r.salary for r in valid) / n
	avg_sale = sum(r.sale for r in valid) / n
	return frappe._dict(
		month=_("Average ({0} months)").format(len(valid)),
		head_count=sum(r.head_count for r in valid) / n,
		salary=avg_salary,
		sale=avg_sale,
		ratio=ratio(avg_salary, avg_sale),
		target=sum(r.target for r in (valid or rows)) / len(valid or rows),
		is_total_row=1,
	)


def get_columns():
	return [
		{"label": _("Month"), "fieldname": "month", "fieldtype": "Data", "width": 160},
		{"label": _("Head Count"), "fieldname": "head_count", "fieldtype": "Float", "precision": 1, "width": 110},
		{"label": _("Salary"), "fieldname": "salary", "fieldtype": "Currency", "width": 150},
		{"label": _("Sale"), "fieldname": "sale", "fieldtype": "Currency", "width": 160},
		{"label": _("Sale Vs Salary Ratio"), "fieldname": "ratio", "fieldtype": "Percent", "width": 170},
		{"label": _("Target"), "fieldname": "target", "fieldtype": "Percent", "width": 100},
		{"label": _("Salary Ratio"), "fieldname": "salary_ratio", "fieldtype": "Link", "options": "Salary Ratio", "width": 150},
	]


def get_chart(rows):
	# Same as the Excel chart: clustered bars (Ratio blue, Target orange) per month
	# plus the Average bar at the end.
	labels = [_("Average") if r.get("is_total_row") else r.month for r in rows]
	return {
		"title": _("Sale Vs Salary Ratio (%)"),
		"data": {
			"labels": labels,
			"datasets": [
				{"name": _("Sale Vs Salary Ratio"), "values": [round(flt(r.ratio), 2) for r in rows]},
				{"name": _("Target"), "values": [round(flt(r.target), 2) for r in rows]},
			],
		},
		"type": "bar",
		"fieldtype": "Percent",
		"colors": ["#5B9BD5", "#ED7D31"],
		"barOptions": {"spaceRatio": 0.4},
	}

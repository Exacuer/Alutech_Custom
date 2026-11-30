# Copyright (c) 2026, Parag and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_link_to_form


class SalaryRatio(Document):
	def validate(self):
		self.validate_duplicate()

	def validate_duplicate(self):
		"""One active (draft or submitted) Salary Ratio per Fiscal Year + Month."""
		existing = frappe.db.get_value(
			"Salary Ratio",
			{
				"fiscal_year": self.fiscal_year,
				"month": self.month,
				"docstatus": ["<", 2],
				"name": ["!=", self.name],
			},
		)
		if existing:
			frappe.throw(
				_("Salary Ratio for {0} {1} already exists: {2}").format(
					self.month, self.fiscal_year, get_link_to_form("Salary Ratio", existing)
				),
				title=_("Duplicate Entry"),
			)

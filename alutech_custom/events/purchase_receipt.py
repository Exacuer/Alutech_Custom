import frappe
from frappe import _
from frappe.utils import flt, get_link_to_form


def create_draft_purchase_invoice(doc, method=None):
	"""Auto-create a Draft Purchase Invoice when a Purchase Receipt (GRN) is submitted.

	Never blocks the GRN submission: any failure is rolled back to a savepoint,
	logged, and surfaced as a warning.
	"""
	if doc.get("is_return"):
		return

	# Already (partially) billed -> skip silently.
	if flt(frappe.db.get_value("Purchase Receipt", doc.name, "per_billed")) > 0:
		return

	existing_pi = frappe.db.get_value(
		"Purchase Invoice Item",
		{"purchase_receipt": doc.name, "docstatus": ["<", 2]},
		"parent",
	)
	if existing_pi:
		return

	frappe.db.savepoint("alutech_auto_pi")
	try:
		pi = _make_pi(doc)
	except Exception:
		frappe.db.rollback(save_point="alutech_auto_pi")
		frappe.log_error(title="Auto PI from GRN failed", reference_doctype=doc.doctype, reference_name=doc.name)
		frappe.msgprint(
			_("Purchase Receipt submitted, but the draft Purchase Invoice could not be created automatically. Please create it manually. See Error Log for details."),
			title=_("Auto Purchase Invoice"),
			indicator="orange",
		)
		return

	frappe.msgprint(
		_("Draft Purchase Invoice {0} created.").format(get_link_to_form("Purchase Invoice", pi.name)),
		title=_("Auto Purchase Invoice"),
		indicator="green",
	)


def _make_pi(doc):
	from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

	pi = make_purchase_invoice(doc.name)

	# Standard Purchase Invoice fields bill_no / bill_date are labelled
	# "Supplier Invoice No" / "Supplier Invoice Date" - reuse them.
	if doc.get("custom_supplier_invoice_no"):
		pi.bill_no = doc.custom_supplier_invoice_no
	if doc.get("custom_supplier_invoice_date"):
		pi.bill_date = doc.custom_supplier_invoice_date

	pi.flags.ignore_permissions = not frappe.has_permission("Purchase Invoice", "create")
	pi.insert()  # docstatus 0 - never submitted
	return pi

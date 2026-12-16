import frappe
from frappe.utils import now_datetime


def before_tests():
	"""A fresh site has no Company, Customer or Item; the tests need one of each."""
	frappe.clear_cache()
	frappe.set_user("Administrator")
	if not frappe.get_list("Company"):
		_complete_setup()
	if not frappe.db.exists("Customer", "_Test POS Customer"):
		frappe.get_doc(
			{"doctype": "Customer", "customer_name": "_Test POS Customer", "customer_type": "Individual"}
		).insert(ignore_permissions=True)
	if not frappe.db.exists("Item", "_Test POS Item"):
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": "_Test POS Item",
				"item_group": frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", limit=1)[0],
				"stock_uom": "Nos",
				"is_stock_item": 0,
				"is_sales_item": 1,
			}
		).insert(ignore_permissions=True)
	frappe.db.commit()  # nosemgrep: frappe-manual-commit


def _complete_setup():
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	year = now_datetime().year
	setup_complete(
		{
			"currency": "NPR",
			"full_name": "Test User",
			"company_name": "_Test POS Improvement Company",
			"timezone": "Asia/Kathmandu",
			"company_abbr": "_TPI",
			"country": "Nepal",
			"fy_start_date": f"{year}-01-01",
			"fy_end_date": f"{year}-12-31",
			"language": "english",
			"email": "test@example.com",
			"password": "test",
			"chart_of_accounts": "Standard",
		}
	)

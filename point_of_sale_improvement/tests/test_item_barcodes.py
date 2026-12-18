import frappe
from frappe.tests import IntegrationTestCase


class TestItemBarcode(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def _enable_item_naming_series(self):
		if not frappe.db.exists("DocType", "Stock Settings"):
			self.skipTest("ERPNext is not installed")
		stock_settings = frappe.get_single("Stock Settings")
		stock_settings.item_naming_by = "Naming Series"
		stock_settings.save(ignore_permissions=True)

	def _item_group(self):
		return frappe.get_all("Item Group", filters={"is_group": 0}, pluck="name", limit=1)[0]

	def _make_item(self, **fields):
		return frappe.get_doc(
			{
				"doctype": "Item",
				"item_name": fields.pop("item_name", "_Test POS Barcode Item"),
				"item_group": fields.pop("item_group", self._item_group()),
				"stock_uom": fields.pop("stock_uom", "Nos"),
				"is_stock_item": 0,
				**fields,
			}
		).insert(ignore_permissions=True)

	def test_native_item_naming_series_prefix_increment_and_barcode_sync(self):
		from erpnext.stock.utils import scan_barcode

		self._enable_item_naming_series()
		dns = frappe.get_single("Document Naming Settings")
		original_options = frappe.get_meta("Item").get_options("naming_series") or "STO-ITEM-.YYYY.-"

		def restore_series():
			dns.transaction_type = "Item"
			dns.naming_series_options = original_options
			dns.update_series()

		self.addCleanup(restore_series)
		dns.transaction_type = "Item"
		dns.naming_series_options = "PSI-.YY.-.####\nSTO-ITEM-.YYYY.-"
		dns.update_series()

		first = self._make_item(naming_series="PSI-.YY.-.####", standard_rate=250)
		second = self._make_item(naming_series="PSI-.YY.-.####", standard_rate=500)

		self.assertRegex(first.item_code, r"^PSI-\d{2}-\d{4}$")
		self.assertEqual(int(second.item_code.rsplit("-", 1)[1]), int(first.item_code.rsplit("-", 1)[1]) + 1)
		self.assertEqual([b.barcode for b in first.barcodes], [first.item_code])

		# Existing explicit barcodes must never be overwritten.
		custom = self._make_item(
			naming_series="PSI-.YY.-.####",
			barcodes=[{"barcode": "CUSTOM-EAN-9988"}],
		)
		self.assertEqual([b.barcode for b in custom.barcodes], ["CUSTOM-EAN-9988"])

		# Generated item_code resolves deterministically via ERPNext's barcode scanner API.
		scanned = scan_barcode(first.item_code)
		self.assertEqual(scanned.get("item_code"), first.name)
		self.assertEqual(scanned.get("barcode"), first.item_code)

	def test_item_code_used_as_another_items_barcode_is_not_added(self):
		from point_of_sale_improvement.point_of_sale_improvement.item_barcodes import sync_item_barcode

		self._enable_item_naming_series()
		self._make_item(barcodes=[{"barcode": "_TEST-PSI-SHARED-1"}])
		item = frappe.new_doc("Item")
		item.item_code = "_TEST-PSI-SHARED-1"
		sync_item_barcode(item)
		# ERPNext's duplicate check has already run, so adding it would fail on the unique key.
		self.assertEqual(item.barcodes, [])

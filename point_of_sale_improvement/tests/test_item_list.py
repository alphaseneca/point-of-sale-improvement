import io
import os
import pathlib
import uuid
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from PIL import Image

from point_of_sale_improvement.point_of_sale_improvement import item_list, item_thumbnails

GET_ITEMS = "erpnext.selling.page.point_of_sale.point_of_sale.get_items"


def photo(name: str, size=1200, is_private=0) -> str:
	"""An image File, as an Item image upload makes it; returns its URL."""
	tag = uuid.uuid4().hex[:6]
	color = (int(tag[0:2], 16), int(tag[2:4], 16), int(tag[4:6], 16))
	buffer = io.BytesIO()
	Image.new("RGB", (size, size), color).save(buffer, "JPEG")
	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{name}_{tag}.jpg",
			"is_private": is_private,
			"content": buffer.getvalue(),
		}
	).insert(ignore_permissions=True)
	return file.file_url


class TestItemThumbnails(IntegrationTestCase):
	def test_thumbnail_is_card_size(self):
		url = photo("_test_pos_photo")
		item_thumbnails.make_thumbnail(url)
		thumbnail = item_thumbnails.thumbnail_urls([url])[url]
		with Image.open(frappe.get_site_path("public", thumbnail.lstrip("/"))) as image:
			self.assertEqual(image.size, (item_thumbnails.SIZE, item_thumbnails.SIZE))

	def test_saving_an_item_queues_its_thumbnail(self):
		item = frappe.get_doc("Item", frappe.get_all("Item", pluck="name", limit=1)[0])
		item.image = photo("_test_pos_item_photo")
		with patch("frappe.enqueue") as enqueue:
			item_thumbnails.queue_for_item(item)
		self.assertEqual(enqueue.call_args.kwargs["file_url"], item.image)

	def test_unchanged_image_does_not_queue(self):
		item = frappe.get_doc("Item", frappe.get_all("Item", pluck="name", limit=1)[0])
		item.image = photo("_test_pos_unchanged_photo")
		with patch("frappe.enqueue"):
			item.save(ignore_permissions=True)
		item.reload()
		item.item_name = f"{item.item_name} Updated"
		with patch("frappe.enqueue") as enqueue:
			item.save(ignore_permissions=True)
		enqueue.assert_not_called()

	def test_private_and_external_images_are_left_alone(self):
		for url in ("/private/files/secret.jpg", "https://example.com/photo.jpg", None):
			self.assertFalse(item_thumbnails._resizable(url), url)

	def test_path_traversal_and_invalid_extensions_are_rejected(self):
		for bad_url in (
			"/files/../private/files/secret.jpg",
			"/files/../../etc/passwd",
			"/files/item.svg",
			"/files/document.pdf",
			"/files/executable.bin",
		):
			self.assertFalse(item_thumbnails._resizable(bad_url), bad_url)

		for good_url in (
			"/files/photo.jpg",
			"/files/PHOTO.JPEG",
			"/files/image.png",
			"/files/card.webp",
			"/files/anim.gif",
		):
			self.assertTrue(item_thumbnails._resizable(good_url), good_url)

	def test_missing_file_on_disk_handled_safely(self):
		# Non-existent file URL should not raise
		item_thumbnails.make_thumbnail("/files/does_not_exist_123.jpg")

	def test_private_and_stale_thumbnails_are_filtered_and_regenerated(self):
		url = photo("_test_pos_stale_photo")
		item_thumbnails.make_thumbnail(url)
		thumb = item_thumbnails.thumbnail_urls([url])[url]
		os.remove(frappe.get_site_path("public", thumb.lstrip("/")))

		# A thumbnail missing on disk is left out, so the POS shows the photo itself
		self.assertEqual(item_thumbnails.thumbnail_urls([url]), {})

		# Regenerating recreates the thumbnail on disk
		item_thumbnails.make_thumbnail(url)
		self.assertIn(url, item_thumbnails.thumbnail_urls([url]))

		# Private File rows must never be returned by thumbnail_urls
		private_url = photo("_test_pos_priv", size=100, is_private=1)
		frappe.db.set_value("File", {"file_url": private_url}, "thumbnail_url", thumb)
		self.assertEqual(item_thumbnails.thumbnail_urls([private_url]), {})

	def test_install_queues_one_job(self):
		with patch("frappe.enqueue") as enqueue:
			item_thumbnails.queue_missing()
		enqueue.assert_called_once()


class TestItemList(IntegrationTestCase):
	def test_pos_item_list_is_served_by_this_app(self):
		self.assertIn(
			"point_of_sale_improvement.point_of_sale_improvement.item_list.get_items",
			frappe.get_hooks("override_whitelisted_methods")[GET_ITEMS],
		)

	def test_items_get_thumbnails_where_they_exist(self):
		with_thumbnail = photo("_test_pos_list_photo")
		item_thumbnails.make_thumbnail(with_thumbnail)
		items = [
			{"item_image": with_thumbnail},
			{"item_image": "/files/no-thumbnail.jpg"},
			{"item_image": None},
		]
		item_list.use_thumbnails(items)
		self.assertTrue(items[0]["item_image"].endswith("_small.jpg"))
		self.assertEqual(items[1]["item_image"], "/files/no-thumbnail.jpg")
		self.assertIsNone(items[2]["item_image"])

	def _ensure_pos_profile(self):
		existing = frappe.get_all("POS Profile", pluck="name", limit=1)
		if existing:
			return existing[0]
		comp = (
			frappe.defaults.get_global_default("default_company")
			or frappe.get_all("Company", pluck="name", limit=1)[0]
		)
		warehouse = frappe.get_all(
			"Warehouse", filters={"company": comp, "is_group": 0}, pluck="name", limit=1
		)[0]
		write_off, cost_center = frappe.get_cached_value(
			"Company", comp, ["write_off_account", "cost_center"]
		)
		mop = frappe.get_all(
			"Mode of Payment Account",
			filters={"company": comp, "default_account": ["is", "set"]},
			pluck="parent",
		)[0]
		doc = frappe.get_doc(
			{
				"doctype": "POS Profile",
				"name": "_Test POS Improvement Profile",
				"company": comp,
				"warehouse": warehouse,
				"write_off_account": write_off,
				"write_off_cost_center": cost_center,
				"selling_price_list": "Standard Selling",
				"payments": [{"mode_of_payment": mop, "default": 1}],
			}
		).insert(ignore_permissions=True)
		return doc.name

	def test_erpnext_access_check_still_applies(self):
		self.assertRaises(
			(frappe.ValidationError, frappe.FrappeTypeError),
			item_list.get_items,
			0,
			40,
			"Standard Selling",
			"",
			["!=", ""],
		)
		profile = self._ensure_pos_profile()
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		self.assertRaises(frappe.PermissionError, item_list.get_items, 0, 40, "Standard Selling", "", profile)

	def test_symlink_and_traversal_thumbnails_are_rejected(self):
		self.assertFalse(
			item_thumbnails._public_file_exists(
				"/files/../../private/files/secret.jpg",
				os.path.realpath(frappe.get_site_path("public", "files")),
			)
		)
		self.assertFalse(item_thumbnails._resizable("/files/..%2f..%2fetc/passwd.jpg"))

	def test_pos_client_js_stays_decoupled_from_printer_integration(self):
		js_dir = pathlib.Path(__file__).resolve().parents[1] / "public" / "js"
		pos_js = (js_dir / "point_of_sale.js").read_text()
		self.assertNotIn("printer_integration", pos_js)
		self.assertNotIn("qz.", pos_js)
		self.assertNotIn("127.0.0.1:9125", pos_js)
		self.assertNotIn("printer_agent", pos_js)

"""Mirror new Item codes into Item Barcode, so scanning an Item's code finds it."""

import frappe


def sync_item_barcode(doc, method=None) -> None:
	"""Attach the generated item_code as a barcode on insert when none is specified."""
	if not doc.is_new() or doc.get("has_variants") or doc.get("barcodes"):
		return
	code = (doc.get("item_code") or doc.get("name") or "").strip()
	# This hook runs after ERPNext's duplicate-barcode check, so a code that is already
	# another Item's barcode would fail on the unique key; the Item saves without one.
	if not code or frappe.db.exists("Item Barcode", {"barcode": code}):
		return
	doc.append("barcodes", {"barcode": code})

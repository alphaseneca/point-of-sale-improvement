"""ERPNext's POS item list with thumbnails instead of full-size photos.

ERPNext's get_items returns each item's original image, so the POS downloads a full
photo for every card. This runs ERPNext's get_items unchanged (it checks access to
the POS Profile) and swaps each image for its thumbnail where one exists.
"""

import frappe

from point_of_sale_improvement.point_of_sale_improvement.item_thumbnails import thumbnail_urls


@frappe.whitelist(methods=["GET", "POST"])
def get_items(
	start: int | str,
	page_length: int | str,
	price_list: str | None,
	item_group: str | None,
	pos_profile: str,
	search_term: str | None = "",
):
	if not isinstance(pos_profile, str) or not pos_profile.strip():
		frappe.throw(frappe._("Valid POS Profile is required."), frappe.ValidationError)
	from erpnext.selling.page.point_of_sale.point_of_sale import get_items as erpnext_get_items

	result = erpnext_get_items(start, page_length, price_list, item_group, pos_profile, search_term)
	use_thumbnails(result.get("items") if isinstance(result, dict) else result)
	return result


def use_thumbnails(items: list[dict] | None):
	if not items:
		return
	thumbnails = thumbnail_urls([item.get("item_image") for item in items])
	for item in items:
		item["item_image"] = thumbnails.get(item.get("item_image"), item.get("item_image"))

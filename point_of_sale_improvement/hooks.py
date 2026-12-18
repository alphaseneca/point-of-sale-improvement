app_name = "point_of_sale_improvement"
app_title = "Point of Sale Improvement"
app_publisher = "alphaseneca"
app_description = "Faster item list, thumbnails and item code scanning for ERPNext Point of Sale"
app_email = "87013161+alphaseneca@users.noreply.github.com"
app_license = "gpl-3.0"

# Frappe installs these first and refuses to uninstall them while this app is installed.
required_apps = ["erpnext"]

page_js = {
	"point-of-sale": "public/js/point_of_sale.js",
}

override_whitelisted_methods = {
	"erpnext.selling.page.point_of_sale.point_of_sale.get_items": (
		"point_of_sale_improvement.point_of_sale_improvement.item_list.get_items"
	)
}

doc_events = {
	"Item": {
		"validate": "point_of_sale_improvement.point_of_sale_improvement.item_barcodes.sync_item_barcode",
		"on_update": "point_of_sale_improvement.point_of_sale_improvement.item_thumbnails.queue_for_item",
	}
}

after_install = "point_of_sale_improvement.point_of_sale_improvement.item_thumbnails.queue_missing"
before_tests = "point_of_sale_improvement.tests.utils.before_tests"

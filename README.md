# Point of Sale Improvement

Additions to ERPNext's own **Point of Sale** (`/desk/point-of-sale`) for ERPNext
v16. The app only adds to the POS through Frappe hooks; uninstalling it leaves the
POS exactly as ERPNext ships it.

## Item list

ERPNext's POS downloads every item's full-size photo, shows only the first 40
items, and freezes the screen while items load. With this app:

- **Thumbnails.** Each item photo gets a 400 px thumbnail, made with Frappe's own
  `File.make_thumbnail` in the background when the item's image is set (and for
  all existing items when the app is installed). The POS item list shows the
  thumbnail; the item form keeps the original. Only public images are resized.
- **Photos load as they scroll into view** (`loading="lazy"`).
- **The whole catalogue can be browsed.** The next 40 items load as the list is
  scrolled; search and item group filters work as before.
- **No screen freeze** while items load.

Measured on 1000 items with full-size photos (about 0.9 MB each) over a 20 Mbit/s
connection: the first screen downloads 0.3 MB of photos instead of 34.8 MB, and is
complete in 5.7 s instead of 19.5 s.

## Scanning an item's code

ERPNext's scan fields (on Sales Invoice, Stock Entry and the other forms with **Scan Barcode**) find
an Item only by its **Barcodes** rows, not by its Item Code. When a new Item is saved without a
barcode, this app adds its Item Code as one, so the code printed on its sticker scans everywhere. An
Item with barcodes keeps them, and a code already used as another Item's barcode is not added.

## Receipts

The 80 mm receipt print formats are configuration, not part of this app: they come with the
deployment.

## Cashiers

The app creates no roles and adds no permissions. ERPNext lets a Sales User submit
POS Invoices, but only a Sales Manager opens and closes POS shifts; give cashiers
the access they need in **Role Permissions Manager**.

## How it works

| Part | Hook |
|---|---|
| Item list returns thumbnails | `override_whitelisted_methods` for ERPNext's `point_of_sale.get_items`; ERPNext's function runs unchanged, including its POS Profile access check |
| Lazy photos, scrolling, no freeze | `page_js` for `point-of-sale`, extending `erpnext.PointOfSale.ItemSelector` |
| Thumbnails for new images | `doc_events`: Item `on_update` |
| Item Code as a barcode | `doc_events`: Item `validate` |
| Thumbnails for existing images | `after_install`: one background job |

Each part is meant to be offered to ERPNext as a pull request; once merged there,
the matching part here is removed.

## Requirements

- Frappe and ERPNext `version-16`
- Background workers running (thumbnails are made in the background)

Frappe installs these first when they are missing, and does not let them be uninstalled
while this app is installed.

## Installation

```bash
bench get-app https://github.com/alphaseneca/point-of-sale-improvement.git --branch main
bench --site <site> install-app point_of_sale_improvement
```

Uninstalling leaves the thumbnails in place; they are ordinary Frappe thumbnails
and the POS simply shows full-size photos again.

## License

GNU General Public License v3.0. See [license.txt](license.txt).

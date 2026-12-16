// ERPNext's Point of Sale item list, made fast for large catalogues:
// - photos load as their cards scroll into view (thumbnails come from the server);
// - the rest of the catalogue loads as the list is scrolled (ERPNext shows only 40);
// - loading items no longer freezes the screen.
// ERPNext's page loads its classes from point-of-sale.bundle.js and then builds the
// POS; the item list class is extended in between, and ERPNext's own page load runs.

// Frappe joins every app's script for this page into one; each keeps its own scope.
(() => {
	const PAGE_LENGTH = 40; // ERPNext's own page size
	const LOAD_AHEAD = 600; // px from the bottom of the list at which the next page loads

	const erpnext_on_page_load = frappe.pages["point-of-sale"].on_page_load;

	frappe.pages["point-of-sale"].on_page_load = function (wrapper) {
		frappe.require("point-of-sale.bundle.js", () => {
			extend_item_selector();
			erpnext_on_page_load(wrapper);
		});
	};

	function extend_item_selector() {
		const ItemSelector = erpnext.PointOfSale.ItemSelector;
		if (ItemSelector.point_of_sale_improvement) return;

		erpnext.PointOfSale.ItemSelector = class extends ItemSelector {
			static point_of_sale_improvement = true;

			get_items({ start = 0, page_length = PAGE_LENGTH, search_term = "" }) {
				const doc = this.events.get_frm().doc;
				const price_list = (doc && doc.selling_price_list) || this.price_list;
				const { item_group, pos_profile } = this;
				return frappe.call({
					method: "erpnext.selling.page.point_of_sale.point_of_sale.get_items",
					args: { start, page_length, price_list, item_group, search_term, pos_profile },
				});
			}

			get_item_html(item) {
				return super
					.get_item_html(item)
					.replace("<img", '<img loading="lazy" decoding="async"');
			}

			render_item_list(items) {
				this.list_epoch = (this.list_epoch || 0) + 1;
				this.loading_more = false;
				this.items = [...(items || [])];
				super.render_item_list(items);
				// A browsed or searched list continues on scroll if not all loaded.
				this.loaded_count = items?.length || 0;
				this.all_loaded = this.loaded_count < PAGE_LENGTH;
				this.load_more_on_scroll();
			}

			load_more_on_scroll() {
				if (this.scroll_bound) return;
				this.scroll_bound = true;
				this.$items_container.on("scroll", () => {
					const list = this.$items_container[0];
					if (list.scrollTop + list.clientHeight >= list.scrollHeight - LOAD_AHEAD)
						this.load_more();
				});
			}

			load_more() {
				if (this.loading_more || this.all_loaded) return;
				this.loading_more = true;
				const epoch = this.list_epoch;
				const search_term = this.search_field?.get_value() || "";
				// frappe.call returns a jQuery promise, which has no finally().
				Promise.resolve(this.get_items({ start: this.loaded_count, search_term }))
					.then(({ message }) => {
						if (epoch !== this.list_epoch) return;
						const items = message?.items || [];
						if (items.length) {
							this.$items_container.append(
								items.map((item) => this.get_item_html(item)).join("")
							);
							this.items = [...(this.items || []), ...items];
							this.loaded_count += items.length;
						}
						this.all_loaded = items.length < PAGE_LENGTH;
					})
					.catch(() => {})
					.finally(() => {
						if (epoch === this.list_epoch) this.loading_more = false;
					});
			}
		};
	}
})();

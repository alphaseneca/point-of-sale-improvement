"""Card-size copies of item photos, made with Frappe's own File.make_thumbnail.

Item photos are often close to a megabyte each, and ERPNext's POS shows them at
card size. A thumbnail is made in the background whenever an item's image is set,
and for existing items when the app is installed. Only public files are resized:
Frappe writes thumbnails to the public folder.
"""

import os

import frappe

SIZE = 400  # sharp on high-density screens at the POS card size
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def queue_for_item(doc, method=None):
	"""Item on_update: a new or changed image gets its thumbnail."""
	if not doc.get("image"):
		return
	if doc.has_value_changed("image") and _resizable(doc.image) and not thumbnail_urls([doc.image]):
		frappe.enqueue(make_thumbnail, file_url=doc.image, queue="short", enqueue_after_commit=True)


def queue_missing():
	"""After install: one background job makes the thumbnails items do not have yet."""
	frappe.enqueue(
		make_missing,
		queue="long",
		timeout=3600,
		job_id="point_of_sale_improvement_item_thumbnails",
		deduplicate=True,
	)


def make_missing():
	images = frappe.get_all("Item", filters={"image": ("is", "set")}, pluck="image", distinct=True)
	done = thumbnail_urls(images)
	for file_url in images:
		if _resizable(file_url) and file_url not in done:
			make_thumbnail(file_url)


def make_thumbnail(file_url: str):
	if not _resizable(file_url):
		return
	name = frappe.db.get_value(
		"File", {"file_url": file_url, "is_folder": 0, "is_private": 0}, "name", order_by="creation asc"
	)
	if not name:
		return
	try:
		file = frappe.get_doc("File", name)
	except frappe.DoesNotExistError:
		return

	if file.is_private or not _resizable(file.file_url):
		return

	public_files_dir = os.path.realpath(frappe.get_site_path("public", "files"))
	if not _public_file_exists(file.file_url, public_files_dir):
		return

	if _public_file_exists(file.thumbnail_url, public_files_dir):
		return

	try:
		file.make_thumbnail(width=SIZE, height=SIZE)
	except Exception:
		frappe.log_error(title="POS Thumbnail Generation Error", message=frappe.get_traceback())


def thumbnail_urls(file_urls: list[str]) -> dict[str, str]:
	"""{image url: thumbnail url} for the public images that have an existing thumbnail on disk."""
	file_urls = list({url for url in file_urls if url})
	if not file_urls:
		return {}
	rows = frappe.get_all(
		"File",
		filters={
			"file_url": ("in", file_urls),
			"is_folder": 0,
			"is_private": 0,
			"thumbnail_url": ("is", "set"),
		},
		fields=["file_url", "thumbnail_url"],
		order_by="creation asc",
	)
	public_files_dir = os.path.realpath(frappe.get_site_path("public", "files"))
	valid = {}
	for row in rows:
		if _public_file_exists(row.thumbnail_url, public_files_dir):
			valid.setdefault(row.file_url, row.thumbnail_url)
	return valid


def _public_file_exists(url: str | None, public_files_dir: str) -> bool:
	if not url or not isinstance(url, str):
		return False
	if not url.startswith("/files/") or ".." in url or "\\" in url or "\0" in url:
		return False
	path = os.path.realpath(frappe.get_site_path("public", url.lstrip("/")))
	return path.startswith(public_files_dir + os.sep) and os.path.exists(path)


def _resizable(file_url: str | None) -> bool:
	if not file_url or not isinstance(file_url, str):
		return False
	if not file_url.startswith("/files/") or ".." in file_url or "\\" in file_url or "\0" in file_url:
		return False
	ext = os.path.splitext(file_url.lower().split("?")[0])[1]
	return ext in ALLOWED_EXTENSIONS

#!/usr/bin/env python3
"""Build the reusable Hugo portfolio from a public Lightroom S3 Publisher catalog."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
UPDATE_DATE_FIELDS = ("updatedAt", "dateModified", "modifiedAt", "uploadedAt", "dateUploaded", "lastModified")


def parse_datetime(value: object) -> datetime | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def photo_capture_datetime(photo: dict) -> datetime | None:
    return parse_datetime(photo.get("dateTaken"))


def photo_update_datetime(photo: dict) -> datetime | None:
    for field in UPDATE_DATE_FIELDS:
        parsed = parse_datetime(photo.get(field))
        if parsed:
            return parsed
    return None


def photo_display_datetime(photo: dict) -> datetime | None:
    return photo_capture_datetime(photo) or photo_update_datetime(photo)


def get_json(url: str, *, missing_ok: bool = False) -> tuple[dict | None, dict[str, str]]:
    request = urllib.request.Request(url, headers={
        "User-Agent": "static-site-builder/1.0",
        "Cache-Control": "no-cache",
    })
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response), dict(response.headers.items())
    except urllib.error.HTTPError as error:
        if missing_ok and error.code == 404:
            return None, {}
        raise RuntimeError(f"Could not read JSON from {url}: {error}") from error
    except (urllib.error.URLError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Could not read JSON from {url}: {error}") from error


def quote_yaml(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def digest(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:12]


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.strip().lower()).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "gallery"


def catalog_route(node: dict, parent_route: str = "/photos") -> str:
    """Use readable, newly owned gallery URLs; SmugMug URLs are only kept for articles."""
    raw = str(node.get("prefix") or node.get("name") or "")
    segments = [part for part in raw.strip("/").split("/") if part]
    if segments and segments[0].lower() == "photos":
        segments = segments[1:]
    if segments:
        return "/photos/" + "/".join(slugify(part) for part in segments)
    return parent_route.rstrip("/") or "/photos"


def catalog_identity(node: dict, parent_route: str = "/photos") -> str:
    return str(node.get("id") or node.get("prefix") or catalog_route(node, parent_route))


def encode_url_path(url: str) -> str:
    """Percent-encode spaces and Unicode in a URL path while preserving URL syntax."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(parts.path, safe="/%:@-._~")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def absolute_object_url(value: str | None, key: str | None, base_url: str) -> str | None:
    if value:
        return encode_url_path(urllib.parse.urljoin(base_url.rstrip("/") + "/", value))
    if key:
        return base_url.rstrip("/") + "/" + urllib.parse.quote(key.lstrip("/"), safe="/")
    return None


def manifest_cache_version(headers: dict[str, str], manifest: dict) -> str:
    """Use manifest validators to give its photo URLs a stable cache version."""
    last_modified = next((value for key, value in headers.items() if key.lower() == "last-modified"), "")
    etag = next((value for key, value in headers.items() if key.lower() == "etag"), "")

    version_parts = []
    if last_modified:
        try:
            modified_at = parsedate_to_datetime(last_modified)
            if modified_at.tzinfo is None:
                modified_at = modified_at.replace(tzinfo=timezone.utc)
            version_parts.append(str(int(modified_at.timestamp())))
        except (TypeError, ValueError, OverflowError, OSError):
            version_parts.append(hashlib.sha1(last_modified.encode("utf-8")).hexdigest()[:10])
    if etag:
        version_parts.append(hashlib.sha1(etag.encode("utf-8")).hexdigest()[:8])
    manifest_json = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    version_parts.append(hashlib.sha256(manifest_json.encode("utf-8")).hexdigest()[:12])
    return "-".join(version_parts)


def add_cache_version(url: str | None, version: str | None) -> str | None:
    if not url or not version:
        return url
    parts = urllib.parse.urlsplit(url)
    existing_query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    signature_fields = {"awsaccesskeyid", "signature", "sig", "token", "access_token"}
    if any(key.lower().startswith(("x-amz-", "x-goog-")) or key.lower() in signature_fields
           for key, _ in existing_query):
        return url
    query = [(key, value) for key, value in existing_query if key != "d"]
    query.append(("d", version))
    return urllib.parse.urlunsplit((
        parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), parts.fragment
    ))


def prepare_photo(photo: dict, base_url: str, cache_version: str | None = None) -> dict:
    variants = []
    for variant in photo.get("variants") or []:
        url = absolute_object_url(variant.get("url"), variant.get("key"), base_url)
        if url:
            variants.append({
                "id": variant.get("id", ""),
                "label": variant.get("label") or variant.get("id", ""),
                "url": url,
                "width": variant.get("width"),
                "height": variant.get("height"),
                "maxEdge": variant.get("maxEdge"),
            })

    variants.sort(key=lambda item: int(item.get("maxEdge") or (100000 if item["id"] == "original" else 0)))
    small = next((item for item in variants if item["id"] == "small"), None)
    best = next((item for item in reversed(variants) if item["id"] in {"fhd", "2k", "4k", "hd", "small"}), None)
    original = next((item for item in variants if item["id"] == "original"), None)
    original_meta = photo.get("original") or {}
    original_url = (original or {}).get("url") or absolute_object_url(
        original_meta.get("url"), original_meta.get("key"), base_url
    )
    thumbnail = small or best or original
    display_image = best or original or (variants[-1] if variants else {})
    highest_variant = max(
        variants,
        key=lambda item: int(item.get("maxEdge") or max(
            int(item.get("width") or 0), int(item.get("height") or 0)
        )),
        default={},
    )
    source_name = ((photo.get("original") or {}).get("fileName")
                   or PurePosixPath(str(photo.get("id") or photo.get("key") or "")).name
                   or "Untitled photograph")
    download_name = source_name
    if "." in source_name:
        source_name = source_name.rsplit(".", 1)[0]
    for variant in variants:
        variant["url"] = add_cache_version(variant["url"], cache_version)
    return {
        "id": str(photo.get("id") or photo.get("key") or ""),
        "title": photo.get("title") or source_name,
        "downloadName": download_name,
        "description": photo.get("description") or photo.get("caption") or "",
        "creator": photo.get("creator") or "",
        "copyright": photo.get("copyright") or "",
        "dateTaken": photo.get("dateTaken") or "",
        "updatedAt": photo.get("updatedAt") or "",
        "cameraModel": photo.get("cameraModel") or "",
        "lens": photo.get("lens") or "",
        "focalLength": photo.get("focalLength") or "",
        "aperture": photo.get("aperture") or "",
        "shutterSpeed": photo.get("shutterSpeed") or "",
        "iso": photo.get("iso") or photo.get("isoSpeedRating") or "",
        "keywords": photo.get("keywords") or [],
        "mediaType": photo.get("mediaType") or "image",
        "thumbnail": add_cache_version((thumbnail or {}).get("url") or absolute_object_url(
            photo.get("thumbnailUrl"), photo.get("thumbnailKey") or photo.get("key"), base_url
        ), cache_version),
        "thumbnailWidth": (thumbnail or {}).get("width") or photo.get("width"),
        "image": add_cache_version(display_image.get("url")
            or absolute_object_url(photo.get("url"), photo.get("key"), base_url), cache_version),
        "imageWidth": display_image.get("width") or photo.get("width"),
        "original": add_cache_version(original_url, cache_version),
        "download": add_cache_version(original_url or highest_variant.get("url") or absolute_object_url(
            photo.get("url"), photo.get("key"), base_url
        ), cache_version),
        "width": photo.get("width") or (original or {}).get("width"),
        "height": photo.get("height") or (original or {}).get("height"),
        "variants": variants,
    }


def yaml_front_matter(values: dict) -> str:
    lines = ["---"]
    for key, value in values.items():
        if isinstance(value, bool):
            rendered = "true" if value else "false"
        elif isinstance(value, (int, float)):
            rendered = str(value)
        else:
            rendered = quote_yaml(value)
        lines.append(f"{key}: {rendered}")
    lines.append("---\n")
    return "\n".join(lines)


def download_catalog(url: str, generated_content: Path, generated_data: Path, base_url: str) -> int:
    index, _ = get_json(url)
    if not isinstance(index.get("collections"), list):
        raise RuntimeError("The catalog must contain a 'collections' array")
    collections_dir = generated_data / "generated" / "collections"
    collections_dir.mkdir(parents=True, exist_ok=True)
    generated_content.mkdir(parents=True, exist_ok=True)

    seen_routes: dict[str, str] = {}
    route_by_identity: dict[str, str] = {}
    cover_by_identity: dict[str, dict] = {}
    gallery_by_identity: dict[str, dict] = {}
    recent_photo_candidates: list[dict] = []
    gallery_count = 0
    seen_routes["/photos"] = "photos-root"

    def visit(nodes: list, parent_route: str = "/photos") -> None:
        nonlocal gallery_count
        for node in nodes:
            if not isinstance(node, dict):
                continue
            node_type = str(node.get("type") or "collection")
            route = catalog_route(node, parent_route)
            identity = catalog_identity(node, parent_route)
            if route in seen_routes and seen_routes[route] != identity:
                if route.rstrip("/") == "/photos":
                    route = f"/photos/{slugify(str(node.get('name') or node.get('id') or 'gallery'))}"
                else:
                    route = f"{route}-{slugify(str(node.get('id') or node.get('name') or 'album'))}"
            seen_routes[route] = identity
            route_by_identity[identity] = route
            key = digest(str(node.get("id") or node.get("prefix") or route))
            page_dir = generated_content / "photos"
            page_dir.mkdir(parents=True, exist_ok=True)

            if node_type == "collectionSet":
                children = node.get("children") or []
                data = {
                    "id": str(node.get("id") or ""),
                    "name": node.get("name") or "Collection",
                    "route": route,
                    "children": [],
                }
                data_file = collections_dir / f"{key}.json"
                data_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                (page_dir / f"{key}.md").write_text(yaml_front_matter({
                    "title": node.get("name") or "Collection",
                    "url": route,
                    "layout": "collection",
                    "dataKey": key,
                    "kind": "folder",
                }), encoding="utf-8")
                visit(children, route)
                data["children"] = [
                    {"title": child.get("name", "Collection"), "url": route_by_identity.get(
                        catalog_identity(child, route), catalog_route(child, route)),
                     "type": child.get("type", "collection"),
                     "cover": cover_by_identity.get(catalog_identity(child, route), {}).get("cover"),
                     "coverWidth": cover_by_identity.get(catalog_identity(child, route), {}).get("coverWidth"),
                     "coverHeight": cover_by_identity.get(catalog_identity(child, route), {}).get("coverHeight"),
                     "photoCount": cover_by_identity.get(catalog_identity(child, route), {}).get("photoCount", 0)}
                    for child in children if isinstance(child, dict)
                ]
                descendants = [
                    cover_by_identity.get(catalog_identity(child, route), {})
                    for child in children if isinstance(child, dict)
                ]
                cover_data = next((item for item in descendants if item.get("cover")), {})
                data["cover"] = cover_data.get("cover")
                data["coverWidth"] = cover_data.get("coverWidth")
                data["coverHeight"] = cover_data.get("coverHeight")
                data["photoCount"] = sum(item.get("photoCount", 0) for item in descendants)
                cover_by_identity[identity] = {
                    "cover": data["cover"],
                    "coverWidth": data["coverWidth"],
                    "coverHeight": data["coverHeight"],
                    "photoCount": data["photoCount"],
                }
                data_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                continue

            manifest_url = node.get("url") or urllib.parse.urljoin(
                base_url.rstrip("/") + "/",
                urllib.parse.quote(str(node.get("manifestKey") or "").lstrip("/"), safe="/"),
            )
            manifest_url = encode_url_path(manifest_url)
            manifest, manifest_headers = get_json(manifest_url, missing_ok=True)
            if manifest is None:
                print(f"Warning: no manifest for empty gallery '{node.get('name') or route}' ({manifest_url})",
                      file=sys.stderr)
                manifest = {"title": node.get("name"), "photos": []}
            cache_version = manifest_cache_version(manifest_headers, manifest)
            photos = [prepare_photo(item, base_url, cache_version)
                      for item in manifest.get("photos", []) if isinstance(item, dict)]
            photos.sort(
                key=lambda photo: photo_display_datetime(photo) or datetime.min.replace(tzinfo=timezone.utc),
                reverse=True,
            )
            cover_photo = next((photo for photo in photos if photo.get("thumbnail") or photo.get("image")), None)
            cover = (cover_photo.get("thumbnail") or cover_photo.get("image")) if cover_photo else None
            cover_width = cover_photo.get("width") if cover_photo else None
            cover_height = cover_photo.get("height") if cover_photo else None
            cover_by_identity[identity] = {
                "cover": cover,
                "coverWidth": cover_width,
                "coverHeight": cover_height,
                "photoCount": len(photos),
            }
            activity_dates = [photo_display_datetime(photo) for photo in photos]
            latest_activity = max((value for value in activity_dates if value), default=None)
            gallery_by_identity[identity] = {
                "title": manifest.get("title") or node.get("name") or "Gallery",
                "url": route,
                "cover": cover,
                "coverWidth": cover_width,
                "coverHeight": cover_height,
                "photoCount": len(photos),
                "updatedAt": latest_activity.isoformat().replace("+00:00", "Z") if latest_activity else "",
            }
            for photo in photos:
                if photo.get("image"):
                    sort_date = photo_display_datetime(photo)
                    recent_photo_candidates.append({
                        "id": photo.get("id") or photo.get("image"),
                        "title": photo.get("title") or "Photograph",
                        "image": photo["image"],
                        "thumbnail": photo.get("thumbnail") or photo["image"],
                        "thumbnailWidth": photo.get("thumbnailWidth") or photo.get("width"),
                        "imageWidth": photo.get("imageWidth") or photo.get("width"),
                        "url": route,
                        "dateTaken": photo.get("dateTaken") or "",
                        "updatedAt": photo.get("updatedAt") or "",
                        "sortDate": sort_date.isoformat().replace("+00:00", "Z") if sort_date else "",
                    })
            data = {
                "id": str(node.get("id") or ""),
                "name": manifest.get("title") or node.get("name") or "Gallery",
                "route": route,
                "prefix": node.get("prefix") or "",
                "cover": cover,
                "coverWidth": cover_width,
                "coverHeight": cover_height,
                "photoCount": len(photos),
                "photos": photos,
            }
            (collections_dir / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            (page_dir / f"{key}.md").write_text(yaml_front_matter({
                "title": data["name"],
                "url": route,
                "layout": "gallery",
                "dataKey": key,
                "photoCount": len(photos),
                "kind": "gallery",
            }), encoding="utf-8")
            gallery_count += 1

    visit(index["collections"])
    if gallery_count == 0:
        raise RuntimeError("No gallery manifests were found in the collection catalog")

    all_galleries = list(gallery_by_identity.values())
    recent_galleries = sorted(
        (gallery for gallery in all_galleries if gallery["photoCount"] and gallery["cover"]),
        key=lambda gallery: parse_datetime(gallery["updatedAt"])
            or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )[:4]

    unique_recent_photos: dict[str, dict] = {}
    for photo in recent_photo_candidates:
        identity = str(photo["id"] or photo["image"])
        current = unique_recent_photos.get(identity)
        if current is None or (parse_datetime(photo["sortDate"]) or datetime.min.replace(tzinfo=timezone.utc)) > (
            parse_datetime(current["sortDate"]) or datetime.min.replace(tzinfo=timezone.utc)
        ):
            unique_recent_photos[identity] = photo
    recent_photos = sorted(
        unique_recent_photos.values(),
        key=lambda photo: parse_datetime(photo["sortDate"])
            or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )[:30]

    def navigation_tree(nodes: list, parent_route: str = "/photos") -> list[dict]:
        items = []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            identity = catalog_identity(node, parent_route)
            route = route_by_identity.get(identity, catalog_route(node, parent_route))
            item = {
                "title": node.get("name") or "Collection",
                "url": route,
                "type": node.get("type", "collection"),
                "cover": cover_by_identity.get(identity, {}).get("cover"),
                "coverWidth": cover_by_identity.get(identity, {}).get("coverWidth"),
                "coverHeight": cover_by_identity.get(identity, {}).get("coverHeight"),
                "photoCount": cover_by_identity.get(identity, {}).get("photoCount", 0),
            }
            if item["type"] == "collectionSet":
                item["children"] = navigation_tree(node.get("children") or [], route)
            items.append(item)
        return items

    def search_tree(nodes: list, parent_route: str = "/photos") -> list[dict]:
        items = []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            identity = catalog_identity(node, parent_route)
            route = route_by_identity.get(identity, catalog_route(node, parent_route))
            item = {"title": node.get("name") or "Collection", "url": route}
            if node.get("type") == "collectionSet":
                item["children"] = search_tree(node.get("children") or [], route)
            items.append(item)
        return items

    root_key = "index"
    root_data = {
        "id": "photos-root",
        "name": "All galleries",
        "route": "/photos",
        "recentGalleries": recent_galleries,
        "recentPhotos": recent_photos,
        "children": navigation_tree(index["collections"]),
        "searchIndex": search_tree(index["collections"]),
    }
    (collections_dir / f"{root_key}.json").write_text(json.dumps(root_data, ensure_ascii=False, indent=2), encoding="utf-8")
    root_page = generated_content / "photos" / "_index.md"
    root_page.parent.mkdir(parents=True, exist_ok=True)
    root_page.write_text(yaml_front_matter({
        "title": "All galleries",
        "url": "/photos/",
        "layout": "collection",
        "dataKey": root_key,
        "kind": "folder",
    }), encoding="utf-8")
    return gallery_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-url", default=os.environ.get("SITE_IMG_COLLECTIONS_URL"),
                        help="Public URL of Lightroom's collections.json (or SITE_IMG_COLLECTIONS_URL)")
    parser.add_argument("--image-base-url", default=os.environ.get("SITE_IMG_BASE_URL"),
                        help="Public base URL for image and manifest object keys (or SITE_IMG_BASE_URL)")
    parser.add_argument("--base-url", default=os.environ.get("SITE_URL"),
                        help="Optional public base URL override (or SITE_URL)")
    parser.add_argument("--cname", default=os.environ.get("SITE_CNAME"),
                        help="Optional hostname to write to the Pages CNAME file (or SITE_CNAME)")
    parser.add_argument("--destination", default="build/site", help="Output directory for the static site")
    args = parser.parse_args()
    if not args.catalog_url:
        parser.error("pass --catalog-url or set SITE_IMG_COLLECTIONS_URL")
    if not args.image_base_url:
        parser.error("pass --image-base-url or set SITE_IMG_BASE_URL")

    with tempfile.TemporaryDirectory(prefix="site-build-") as temporary:
        source = Path(temporary) / "source"

        def ignore_build_files(directory: str, names: list[str]) -> set[str]:
            ignored = {".git", ".env", ".DS_Store", ".playwright-cli", ".playwright-mcp",
                       "hugo_build.lock", "site", "build", "public", "resources", "__pycache__"}
            return {name for name in names if name in ignored}

        shutil.copytree(ROOT, source, ignore=ignore_build_files)
        content = source / "content"
        data = source / "data"
        gallery_count = download_catalog(args.catalog_url, content, data, args.image_base_url)
        destination = Path(args.destination).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = ["hugo", "--source", str(source)]
        if args.base_url:
            command.extend(["--baseURL", args.base_url])
        command.extend(["--destination", str(destination), "--minify"])
        subprocess.run(command, check=True)
        if args.cname:
            (destination / "CNAME").write_text(args.cname.strip() + "\n", encoding="utf-8")
    print(f"Built {gallery_count} galleries into {Path(args.destination).resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Build failed: {error}", file=sys.stderr)
        raise SystemExit(1)

"""
Poly Haven's public API (https://api.polyhaven.com) as a Conflux Vault online library.

Conflux does the heavy lifting (core/vault/providers.py OnlineProvider): it caches the catalogue in the studio's
Vault download folder, caches thumbnails on each machine, downloads a variant once into the shared folder, checks
every file's MD5 and makes it read-only. This module only turns Poly Haven's answers into catalogue entries and
variants.

API terms (https://polyhaven.com/our-api): free for any use, every request sends a unique User-Agent (Conflux sends
Conflux-Vault/<version>), and products using the live API show a "Powered by Poly Haven" credit (the Vault view
shows `credit` under the tabs). The assets themselves are CC0.

Endpoints used (all in this file, so an API change is one edit and one Exchange release):
    /assets?t=hdris|textures|models     {id: asset}
    /files/<id>                         the files of one asset (see fetch_variants)
"""

import urllib.parse

from core.vault import DownloadFile, OnlineProvider, Variant

API = "https://api.polyhaven.com"
SITE = "https://polyhaven.com"

# Poly Haven type -> (API type name, Conflux item type)
TYPES = {
    0: ("hdris", "hdri"),
    1: ("textures", "texture"),
    2: ("models", "model"),
}

# Package keys in /files: one main file plus its "include" files (textures, .bin), best for pipelines first
PACKAGES = ("usd", "mtlx", "gltf", "fbx", "blend")
HDRI_FORMATS = ("exr", "hdr")
MAP_FORMATS = ("exr", "png", "jpg")
# The map a "maps" variant opens with
MAIN_MAPS = ("Diffuse", "diffuse", "Color", "albedo")
# Keys of /files that are neither packages nor texture maps
NOT_MAPS = set(PACKAGES) | {"hdri", "backplates", "colorchart", "tonemapped"}


def resolution_order(resolution):
    """'1k' < '2k' < '16k'; anything unknown last."""
    text = str(resolution).lower().rstrip("k")
    try:
        return float(text)
    except ValueError:
        return 1e9


def thumbnail_url(asset_id, url=None):
    """The 256px thumbnail as PNG (the API's own URL asks for WebP, which not every Qt build reads)."""
    if url:
        parts = urllib.parse.urlsplit(url)
        query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k != "format"]
        return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))
    quoted = urllib.parse.quote(str(asset_id))
    return f"https://cdn.polyhaven.com/asset_img/thumbs/{quoted}.png?width=256&height=256"


def catalogue_entry(asset_id, asset):
    """One /assets entry as a Conflux catalogue entry."""
    api_type, item_type = TYPES.get(asset.get("type"), (None, "other"))
    authors = asset.get("authors") or {}
    categories = [c for c in (asset.get("categories") or []) if c and c != "all"]
    tags = list(asset.get("tags") or [])
    for value in (asset.get("attributes") or {}).values():   # weather, condition, material... help searching
        for word in (value if isinstance(value, list) else [value]):
            if isinstance(word, str) and word not in tags:
                tags.append(word.replace("_", " "))
    entry = {
        "id": asset_id,
        "name": asset.get("name") or asset_id,
        "item_type": item_type,
        "categories": categories or ["other"],
        "tags": tags,
        "licence": "CC0",
        "author": ", ".join(authors) if isinstance(authors, dict) else str(authors or ""),
        "revision": asset.get("files_hash") or str(asset.get("date_published") or ""),
        "thumbnail_url": thumbnail_url(asset_id, asset.get("thumbnail_url")),
        "page_url": f"{SITE}/a/{urllib.parse.quote(str(asset_id))}",
        "description": asset.get("description") or "",
        "category_path": asset.get("category") or "",
    }
    details = []   # extra rows of the Vault details panel
    if asset.get("category"):
        details.append(["Category", str(asset["category"]).replace("/", " › ")])
    largest = asset.get("max_resolution") or []
    if largest:
        details.append(["Largest", f"{round(largest[0] / 1024)}k ({largest[0]} × {largest[1]})"
                        if len(largest) == 2 else str(largest[0])])
    dimensions = asset.get("dimensions") or []
    if item_type == "model" and len(dimensions) == 3:
        details.append(["Size (m)", " × ".join(f"{d / 1000:.2f}" for d in dimensions)])
    elif item_type == "texture" and len(dimensions) == 2:
        details.append(["Covers (m)", " × ".join(f"{d / 1000:g}" for d in dimensions)])
    if asset.get("polycount"):
        details.append(["Polygons", f"{asset['polycount']:,}"])
    entry["details"] = details
    if item_type == "hdri":
        entry["colour_spaces"] = ["lin_rec709"]   # Poly Haven HDRIs are linear Rec.709 (sRGB primaries)
    return entry


def _file(info, rel_path):
    return DownloadFile(url=info["url"], rel_path=rel_path, size=info.get("size"), md5=info.get("md5"))


def _basename(url):
    return urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])


def variants_from_files(item_type, files):
    """
    /files/<id> as Variants, smallest resolution first:
      HDRIs                 "hdri": {res: {"exr"|"hdr": file}}                       -> one file
      textures and models   "usd"|"mtlx"|"gltf"|"fbx"|"blend": {res: {fmt: file}}    -> the file + its "include"
                            maps "Diffuse"|"nor_gl"|...: {res: {"jpg"|"png"|"exr": file}} -> every map, one format
    A file is {"url", "md5", "size"} (+ "include": {relative path: file} for packages).
    """
    variants = []
    if item_type == "hdri" or "hdri" in files:
        for resolution, formats in (files.get("hdri") or {}).items():
            for fmt in HDRI_FORMATS:
                info = (formats or {}).get(fmt)
                if info and info.get("url"):
                    name = _basename(info["url"])
                    variants.append(Variant(resolution, fmt, files=[_file(info, name)], main=name))
        return _sorted(variants)

    for package in PACKAGES:
        for resolution, formats in (files.get(package) or {}).items():
            for fmt, info in (formats or {}).items():
                if not info or not info.get("url"):
                    continue
                name = _basename(info["url"])
                downloads = [_file(info, name)]
                for rel_path, extra in sorted((info.get("include") or {}).items()):
                    if extra and extra.get("url"):
                        downloads.append(_file(extra, rel_path.replace("\\", "/").lstrip("/")))
                variants.append(Variant(resolution, package, files=downloads, main=name))

    maps = {key: value for key, value in files.items() if key not in NOT_MAPS and isinstance(value, dict)}
    by_variant = {}
    for map_name, resolutions in maps.items():
        for resolution, formats in resolutions.items():
            for fmt in MAP_FORMATS:
                info = (formats or {}).get(fmt) if isinstance(formats, dict) else None
                if info and info.get("url"):
                    by_variant.setdefault((resolution, fmt), []).append((map_name, info))
    for (resolution, fmt), found in by_variant.items():
        downloads = [_file(info, _basename(info["url"])) for _name, info in sorted(found, key=lambda f: f[0])]
        main = next((_basename(info["url"]) for want in MAIN_MAPS for name, info in found if name == want),
                    downloads[0].rel_path)
        variants.append(Variant(resolution, fmt, files=downloads, main=main))
    return _sorted(variants)


def _sorted(variants):
    order = list(PACKAGES) + list(HDRI_FORMATS) + list(MAP_FORMATS)
    return sorted(variants, key=lambda v: (resolution_order(v.resolution),
                                           order.index(v.format) if v.format in order else len(order)))


class PolyHavenProvider(OnlineProvider):
    kind = "polyhaven"
    label = "Poly Haven"
    icon = "icon.svg"
    description = "Free CC0 HDRIs, textures and models from polyhaven.com"
    credit = 'Powered by <a href="https://polyhaven.com">Poly Haven</a>. Assets are CC0.'
    catalogue_version = 1

    def fetch_catalogue(self):
        assets = []
        for api_type, _item_type in TYPES.values():
            found = self.get_json(f"{API}/assets?t={api_type}")
            if not isinstance(found, dict):
                raise ValueError(f"Poly Haven answered /assets?t={api_type} with {type(found).__name__}")
            assets.extend(catalogue_entry(asset_id, asset) for asset_id, asset in found.items()
                          if isinstance(asset, dict))
        return assets

    def fetch_variants(self, asset):
        asset_id = urllib.parse.quote(str(asset["id"]))
        files = self.get_json(f"{API}/files/{asset_id}")
        return variants_from_files(asset.get("item_type"), files or {})

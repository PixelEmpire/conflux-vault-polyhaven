"""Poly Haven vault: catalogue entries, variants from /files, and downloads through Conflux's Vault."""

import hashlib
import io
import json
import os
import shutil
import stat

import pytest

from conftest import FIXTURES, PLUGIN_DIR


def _fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as file:
        return json.load(file)


# ==================== Catalogue ====================

def test_catalogue_entries():
    from conflux_polyhaven.provider import catalogue_entry
    assets = _fixture("assets.json")
    hdri = catalogue_entry("aarfontein_dawn", assets["hdris"]["aarfontein_dawn"])
    assert hdri["item_type"] == "hdri"
    assert hdri["name"] == "Aarfontein Dawn"
    assert "skies" in hdri["categories"]
    assert hdri["licence"] == "CC0"
    assert hdri["author"] == "Jarod Guest, Greg Zaal"
    assert hdri["revision"] == "ad9005b096cf67d5526568356f4919a73c6e3cf6"
    assert "format=" not in hdri["thumbnail_url"]           # PNG, not WebP
    assert hdri["thumbnail_url"].startswith("https://cdn.polyhaven.com/asset_img/thumbs/aarfontein_dawn.png?")
    assert {"clear", "sunrise", "natural"} <= set(hdri["tags"])   # attributes help searching
    assert hdri["page_url"] == "https://polyhaven.com/a/aarfontein_dawn"
    assert ["Largest", "24k (24576 × 12288)"] in hdri["details"]
    assert hdri["colour_spaces"] == ["lin_rec709"]

    texture = catalogue_entry("aerial_asphalt_01", assets["textures"]["aerial_asphalt_01"])
    assert texture["item_type"] == "texture"
    assert ["Covers (m)", "30 × 30"] in texture["details"]
    assert "man made" in texture["tags"]
    model = catalogue_entry("ArmChair_01", assets["models"]["ArmChair_01"])
    assert model["item_type"] == "model"
    assert ["Polygons", "5,626"] in model["details"]
    assert ["Size (m)", "0.85 × 0.77 × 1.07"] in model["details"]
    assert ["Category", "Furniture › Seating › Chairs"] in model["details"]


# ==================== Variants ====================

def test_hdri_variants():
    from conflux_polyhaven.provider import variants_from_files
    variants = variants_from_files("hdri", _fixture("files.json")["aarfontein_dawn"])
    labels = [v.label for v in variants]
    assert labels[:4] == ["1k EXR", "1k HDR", "2k EXR", "2k HDR"]
    assert labels[-2:] == ["24k EXR", "24k HDR"]
    assert len(variants) == 12                              # colorchart and tonemapped aren't offered
    first = variants[0]
    assert first.main == "aarfontein_dawn_1k.exr"
    assert [(f.rel_path, f.md5) for f in first.files] == [("aarfontein_dawn_1k.exr", "e3")]


def test_texture_variants():
    from conflux_polyhaven.provider import variants_from_files
    variants = variants_from_files("texture", _fixture("files.json")["aerial_asphalt_01"])
    assert [v.label for v in variants] == ["1k MTLX", "1k GLTF", "1k BLEND", "1k EXR", "1k PNG", "1k JPG",
                                           "2k MTLX"]
    mtlx = variants[0]
    assert mtlx.main == "aerial_asphalt_01_1k.mtlx"
    assert [f.rel_path for f in mtlx.files] == ["aerial_asphalt_01_1k.mtlx",
                                                "textures/aerial_asphalt_01_diff_1k.jpg",
                                                "textures/aerial_asphalt_01_nor_gl_1k.exr",
                                                "textures/aerial_asphalt_01_rough_1k.jpg"]
    assert mtlx.size == 4768 + 635143 + 1682254 + 312445
    gltf = variants[1]
    assert "aerial_asphalt_01.bin" in [f.rel_path for f in gltf.files]   # shared .bin, from the 8k folder
    jpg = next(v for v in variants if v.label == "1k JPG")
    assert jpg.main == "aerial_asphalt_01_diff_1k.jpg"                  # opens with the colour map
    assert sorted(f.rel_path for f in jpg.files) == ["aerial_asphalt_01_diff_1k.jpg",
                                                     "aerial_asphalt_01_nor_gl_1k.jpg",
                                                     "aerial_asphalt_01_rough_1k.jpg"]


def test_model_variants():
    from conflux_polyhaven.provider import variants_from_files
    variants = variants_from_files("model", _fixture("files.json")["ArmChair_01"])
    assert [v.label for v in variants] == ["1k USD", "1k GLTF", "1k FBX", "1k JPG"]
    usd = variants[0]
    assert usd.main == "ArmChair_01_1k.usdc"
    assert [f.rel_path for f in usd.files] == ["ArmChair_01_1k.usdc", "textures/Armchair_01_diff_1k.jpg"]


def test_odd_answers_are_skipped():
    from conflux_polyhaven.provider import variants_from_files
    assert variants_from_files("hdri", {"hdri": {"1k": {"exr": {}}}}) == []
    assert variants_from_files("texture", {"blend": {"1k": None}, "Diffuse": {"1k": "nonsense"}}) == []


# ==================== Through Conflux ====================

class _Web:
    """Stands in for Poly Haven: JSON answers and file bytes by URL."""

    def __init__(self):
        self.json = {}
        self.files = {}
        self.requests = []

    def provider_class(self, base):
        web = self

        class Offline(base):
            def get_json(self, url, timeout=60):
                web.requests.append(url)
                assert "Conflux-Vault/" in self.user_agent()
                return web.json[url]

            def open_url(self, url, timeout=60):
                web.requests.append(url)
                return io.BytesIO(web.files[url])
        return Offline


def _studio_folder(studio, *parts):
    root = studio.global_config["storage_roots"][0]["linux"]
    path = os.path.join(root, *parts)
    os.makedirs(path, exist_ok=True)
    return path


def test_plugin_registers_and_unloads(studio, tmp_path):
    from core.plugin_manager import PluginManager
    from core.vault import providers
    plugins = tmp_path / "plugins"
    shutil.copytree(PLUGIN_DIR, plugins / "polyhaven")
    manager = PluginManager(plugin_dir=str(plugins))
    manager.load_plugins()
    provider_class = providers.provider_class("polyhaven")
    assert provider_class is not None and provider_class.label == "Poly Haven"
    assert os.path.isabs(provider_class.icon) and provider_class.icon.endswith("icon.svg")
    assert "Powered by" in provider_class.credit
    manager.unload("vault_polyhaven")
    assert providers.provider_class("polyhaven") is None


def test_browse_and_download_a_model(studio, tmp_path):
    from conflux_polyhaven import provider as polyhaven
    from core.vault import VaultManager, providers
    web = _Web()
    for api_type in ("hdris", "textures", "models"):
        web.json[f"{polyhaven.API}/assets?t={api_type}"] = _fixture("assets.json")[api_type]
    usd_bytes, tex_bytes = b"#usda 1.0", b"jpeg pixels"
    usd_url = "https://dl.polyhaven.org/file/ph-assets/Models/usd/1k/ArmChair_01/ArmChair_01_1k.usdc"
    tex_url = "https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/ArmChair_01/Armchair_01_diff_1k.jpg"
    web.files = {usd_url: usd_bytes, tex_url: tex_bytes}
    md5 = {url: hashlib.md5(data).hexdigest() for url, data in web.files.items()}
    texture = {"url": tex_url, "size": len(tex_bytes), "md5": md5[tex_url]}
    web.json[f"{polyhaven.API}/files/ArmChair_01"] = {
        "usd": {"1k": {"usd": {"url": usd_url, "size": len(usd_bytes), "md5": md5[usd_url],
                               "include": {"textures/Armchair_01_diff_1k.jpg": texture}}}},
        "Diffuse": {"1k": {"jpg": texture}}}

    providers.register_provider(web.provider_class(polyhaven.PolyHavenProvider), owner="vault_polyhaven")
    download_root = _studio_folder(studio, "vault")
    manager = VaultManager(config={"vault": {"download_root": "{probe}/vault"}})
    vault = next(v for v in manager.vaults_for_project(studio.project) if v["kind"] == "polyhaven")
    provider = manager.provider(vault)
    assert [e.path for e in provider.list("")] == ["hdri", "model", "texture"]
    assert [e.display_name for e in provider.search("gothic chair")] == ["Arm Chair 01"]
    chair = next(e for e in provider.list("model/furniture") if not e.is_folder)
    assert chair.licence == "CC0"

    usd = provider.variants(chair)[0]
    assert usd.label == "1k USD"
    folder = provider.download(chair, usd)
    assert folder == os.path.join(download_root, "polyhaven", "model", "ArmChair_01", "1k_usd")
    assert open(os.path.join(folder, "ArmChair_01_1k.usdc"), "rb").read() == usd_bytes
    texture_file = os.path.join(folder, "textures", "Armchair_01_diff_1k.jpg")
    assert open(texture_file, "rb").read() == tex_bytes
    assert not os.stat(texture_file).st_mode & stat.S_IWUSR
    assert provider.list("model/furniture")[0].downloaded == ["1k USD"]
    item = studio.db.get_vault_items(vault["id"], source_ids=["ArmChair_01"])[0]
    assert item["source_revision"] == "8a04"
    assert item["licence"] == "CC0"


def test_a_bad_download_is_refused(studio):
    from conflux_polyhaven import provider as polyhaven
    from core.vault import VaultManager, providers
    web = _Web()
    web.json[f"{polyhaven.API}/assets?t=hdris"] = _fixture("assets.json")["hdris"]
    web.json[f"{polyhaven.API}/assets?t=textures"] = {}
    web.json[f"{polyhaven.API}/assets?t=models"] = {}
    url = "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/1k/aarfontein_dawn_1k.exr"
    web.files[url] = b"truncated"
    web.json[f"{polyhaven.API}/files/aarfontein_dawn"] = {
        "hdri": {"1k": {"exr": {"url": url, "size": 100, "md5": "0c647f1406d4c58045317260b9524a13"}}}}
    providers.register_provider(web.provider_class(polyhaven.PolyHavenProvider), owner="vault_polyhaven")
    _studio_folder(studio, "vault")
    manager = VaultManager(config={"vault": {"download_root": "{probe}/vault"}})
    vault = next(v for v in manager.vaults_for_project(studio.project) if v["kind"] == "polyhaven")
    provider = manager.provider(vault)
    sky = next(e for e in provider.list("hdri/skies") if not e.is_folder)
    with pytest.raises(ValueError, match="checksum"):
        provider.download(sky, provider.variants(sky)[0])

# Conflux Vault: Poly Haven

Adds [Poly Haven](https://polyhaven.com)'s free CC0 HDRIs, textures and models to the **Vault** view of Conflux's
Project Browser.

- Browse by type (HDRIs, Texture sets, Models) and Poly Haven's categories, with thumbnails, or search names, tags
  and attributes (weather, condition, material...) from the filter box (Enter searches every vault).
- Pick a **resolution** and **format** in the details panel, then **Download**:

| Type | Formats |
| --- | --- |
| HDRI | EXR, HDR (1k to 24k) |
| Texture set | MaterialX, glTF, Blender (each with its maps), or every map as EXR, PNG or JPG |
| Model | USD (.usdc), FBX, glTF, Blender, each with its textures; or its maps on their own |

- Each variant is downloaded **once** into the studio's Vault download folder, so the whole studio shares one copy:
  `{download folder}/polyhaven/<type>/<asset>/<resolution>_<format>/`. Every file is checked against Poly Haven's
  MD5 and made read-only. Use **Make Editable Copy in Project Vault** to change one.
- The catalogue (about 2,400 assets) is cached in the download folder and refreshed once a day (Preferences >
  Vault), so it still browses when the internet is down.

Free, MIT licensed. Not made or endorsed by Poly Haven. Its assets are [CC0](https://polyhaven.com/license).
Needs Conflux with Vault (DB v18+).

## Install

1. An administrator gets **Vault: Poly Haven** from the **Exchange** in the Plugin Manager (or from the Vault
   view's **⋯ > Get Online Vaults**), or **Install from File...** with a `.cfxp` from this repository's releases.
2. **Preferences > Vault**: set the **download folder** (a folder on a storage root, for example
   `{root_b}/vault`) and, if you like, the **largest resolution** anyone may download.
3. The **Poly Haven** tab appears in every project's Vault. Switch the plugin off for one project in that project's
   plugins (Plugin Manager or Project Settings) to hide it there.

Downloading needs the **Vault downloads** permission (every role has it by default).

## Poly Haven's API terms

Poly Haven's API is free for any use. Conflux sends its own User-Agent (`Conflux-Vault/<version>`) and the Vault
view shows **Powered by Poly Haven** under the tabs while this vault is open, as
[their API page](https://polyhaven.com/our-api) asks. Poly Haven is funded by its supporters: consider
[supporting them](https://www.patreon.com/polyhaven) if your studio uses it a lot.

## Development

```
git clone https://github.com/PixelEmpire/conflux-vault-polyhaven
CONFLUX_ROOT=../Conflux python -m pytest         # tests run inside a Conflux checkout, offline
```

- `polyhaven/` is the plugin (`plugin.json`, `plugin.py`, `conflux_polyhaven/provider.py`). Every Poly Haven
  endpoint is in `provider.py`, so an API change is one edit and one release.
- `exchange/` holds the Exchange page's icon and screenshots (never packaged).
- Releasing: bump `version` in `polyhaven/plugin.json`, add a CHANGELOG entry, then
  `git tag -a v1.0.1 -m "What's new" && git push --tags`. The `release` workflow builds and signs the package and
  adds it to the Conflux Exchange after approval (secrets in the `release` environment, see
  `.github/workflows/release.yml`).

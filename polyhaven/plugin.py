"""
Conflux Vault: Poly Haven. Adds Poly Haven (free CC0 HDRIs, textures and models) as an online vault in the
Project Browser's Vault view. Downloads go once into the studio's Vault download folder (Preferences > Vault).
"""

import sys


def _fresh_modules():
    """Drops this plugin's helper modules from a previous load, so Reload Plugins picks up changed files."""
    for name in list(sys.modules):
        if name == "conflux_polyhaven" or name.startswith("conflux_polyhaven."):
            del sys.modules[name]


def register(conflux):
    _fresh_modules()
    from conflux_polyhaven.provider import PolyHavenProvider
    conflux.add_vault_provider(PolyHavenProvider)

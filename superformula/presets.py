# SPDX-License-Identifier: GPL-3.0-or-later
"""Starting shapes. Anything not listed keeps its default, which is a sphere."""


def _curve(name, m, n1, n2, n3, a=1.0, b=1.0):
    values = dict(m=m, n1=n1, n2=n2, n3=n3, a=a, b=b)
    return {f"{name}_{key}": value for key, value in values.items()}


PRESETS = {
    "SPHERE": ("Sphere", {}),
    "ROUNDED_BOX": ("Rounded Box", _curve("around", 4, 8, 8, 8) | _curve("profile", 4, 8, 8, 8)),
    "CYLINDER": ("Cylinder", _curve("around", 0, 2, 2, 2) | _curve("profile", 4, 30, 30, 30)),
    "LIMB": ("Limb", {"size": (0.5, 0.5, 2.0)}
             | _curve("around", 3, 5, 6, 6) | _curve("profile", 4, 3, 3, 3)),
    "STARFISH": ("Starfish", {"size": (2.0, 2.0, 0.6)}
                 | _curve("around", 5, 0.12, 1.7, 1.7) | _curve("profile", 4, 2, 2, 2)),
    "FLOWER": ("Flower", {"size": (2.0, 2.0, 0.8)}
               | _curve("around", 8, 2, 6, 6, 1.0, 0.7) | _curve("profile", 4, 2, 2, 2)),
    "PUMPKIN": ("Pumpkin", {"size": (2.0, 2.0, 1.5)}
                | _curve("around", 10, 3, 1.0, 1.0) | _curve("profile", 4, 3, 3, 2)),
    "CRYSTAL": ("Crystal", {"size": (1.0, 1.0, 2.0)}
                | _curve("around", 6, 100, 43.5, 43.5) | _curve("profile", 4, 1, 1, 1)),
}

PRESET_ITEMS = [(key, label, "") for key, (label, _) in PRESETS.items()]

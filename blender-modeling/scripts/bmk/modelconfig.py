"""model-config.json: the decisions that shape a project, in one place.

    {"version": 1,
     "name": "knight",
     "subject": "character",
     "style": {"id": "low-poly-faceted", "notes": "flat shaded, painted planes"},
     "modular": {"enabled": true, "skeleton": "same-bones", "notes": ""},
     "target": {"engine": "godot", "format": "glb", "triangle_budget": 6000},
     "rig": {"rigged": true, "profile": "godot-humanoid", "face": "bones",
             "fingers": "thumb, index, other three together",
             "rest_pose": "reference pose", "animation": "test poses only"}}

A value of null means the user has not decided yet: ask, do not guess.
In a modular project the variants are the folders variants/<name>/ that hold
a variant.py; the config does not list them.
"""

import json
import os

from . import cli

FILE = "model-config.json"

# id -> what it means
STYLES = {
    "low-poly-faceted": "few polygons, flat shaded, the planes are part of the look",
    "low-poly-smooth": "few polygons, smooth shaded",
    "stylized": "smooth, exaggerated forms at a medium polygon count",
    "realistic": "real-world proportions and surface detail",
    "voxel": "built from cubes on a grid",
    "other": "none of the above: describe it in style.notes",
}
SUBJECTS = ("character", "creature", "prop", "vehicle", "furniture", "architecture", "environment", "other")
SKELETON_RULES = {
    "same-bones": "every variant has the same bone names and parents; joints follow each variant's proportions",
    "identical": "every variant has the same bones in the same places",
    "free": "variants may differ in bones",
}
DEFAULT = {
    "version": 1,
    "name": None,
    "subject": None,
    "style": {"id": None, "notes": ""},
    "modular": {"enabled": None, "skeleton": None, "notes": ""},
    "target": {"engine": None, "format": None, "triangle_budget": None},
    "rig": {"rigged": None, "profile": None, "face": None, "fingers": None, "rest_pose": None, "animation": None},
}
# reference documents worth reading for a config, as (test, file)
_DOCS = (
    (lambda c: (c["style"]["id"] or "").startswith("low-poly"), "low-poly.md"),
    (lambda c: c["subject"] in ("character", "creature"), "character-modeling.md"),
    (lambda c: c["subject"] == "character", "faces-and-hands.md"),
    (lambda c: c["subject"] in ("prop", "vehicle", "furniture", "architecture"), "hard-surface.md"),
    (lambda c: c["modular"]["enabled"], "modular-characters.md"),
    (lambda c: c["rig"]["rigged"], "rigging.md"),
)


def path(root):
    return os.path.join(root, FILE)


def _filled(data, default):
    """data with every key of default present (missing ones as in default)."""
    out = dict(data)
    for key, value in default.items():
        if isinstance(value, dict):
            out[key] = _filled(data.get(key) if isinstance(data.get(key), dict) else {}, value)
        elif key not in out:
            out[key] = value
    return out


def load(root):
    """The project's config with every known key present, or None when it has no file."""
    p = path(root)
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        raise cli.ToolError("%s is not valid JSON: %s" % (FILE, e))
    if not isinstance(data, dict):
        raise cli.ToolError("%s must hold a JSON object" % FILE)
    return _filled(data, DEFAULT)


def load_default():
    return json.loads(json.dumps(DEFAULT))


def save(root, cfg):
    with open(path(root), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)
        f.write("\n")


def is_modular(cfg):
    return bool(cfg and cfg["modular"]["enabled"])


def variants(root):
    """Names of the variant folders: variants/<name>/variant.py."""
    base = os.path.join(root, "variants")
    if not os.path.isdir(base):
        return []
    return sorted(n for n in os.listdir(base) if os.path.isfile(os.path.join(base, n, "variant.py")))


def undecided(cfg):
    """Dotted keys the user has not decided. Rig details only count once the model is to be rigged,
    the skeleton rule only for a modular project."""
    out = []
    for key in ("name", "subject"):
        if cfg[key] is None:
            out.append(key)
    if cfg["style"]["id"] is None:
        out.append("style.id")
    if cfg["modular"]["enabled"] is None:
        out.append("modular.enabled")
    elif cfg["modular"]["enabled"] and cfg["modular"]["skeleton"] is None and cfg["rig"]["rigged"] is not False:
        out.append("modular.skeleton")
    for key in ("engine", "format", "triangle_budget"):
        if cfg["target"][key] is None:
            out.append("target." + key)
    if cfg["rig"]["rigged"] is None:
        out.append("rig.rigged")
    elif cfg["rig"]["rigged"]:
        out.extend("rig." + k for k in ("profile", "face", "fingers", "rest_pose", "animation") if cfg["rig"][k] is None)
    return out


def problems(cfg, root):
    out = []
    style = cfg["style"]["id"]
    if style is not None and style not in STYLES:
        out.append("style.id %r is not a known style. Known: %s" % (style, ", ".join(STYLES)))
    if cfg["subject"] is not None and cfg["subject"] not in SUBJECTS:
        out.append("subject %r is not one of: %s" % (cfg["subject"], ", ".join(SUBJECTS)))
    rule = cfg["modular"]["skeleton"]
    if rule is not None and rule not in SKELETON_RULES:
        out.append("modular.skeleton %r is not one of: %s" % (rule, ", ".join(SKELETON_RULES)))
    for key in ("modular.enabled", "rig.rigged"):
        a, b = key.split(".")
        if cfg[a][b] not in (None, True, False):
            out.append("%s must be true, false or null" % key)
    budget = cfg["target"]["triangle_budget"]
    if budget not in (None, "none") and not (isinstance(budget, int) and budget > 0):
        out.append('target.triangle_budget must be a positive whole number, "none" or null')
    found = variants(root)
    if is_modular(cfg) and not found:
        out.append("the project is modular but has no variants/<name>/variant.py yet "
                   "(new_project.sh <dir> --variant <name>)")
    if found and not is_modular(cfg):
        out.append("variants/ holds %s but modular.enabled is not true" % ", ".join(found))
    unknown = sorted(k for k in cfg if k not in DEFAULT)
    for section, default in DEFAULT.items():
        if isinstance(default, dict):
            unknown.extend("%s.%s" % (section, k) for k in sorted(cfg[section]) if k not in default)
    if unknown:
        out.append("keys this toolkit does not know (kept, not used): %s" % ", ".join(unknown))
    return out


def reading(cfg):
    """Reference documents of the skill that match this config."""
    return ["references/" + doc for test, doc in _DOCS if test(cfg)]


def budget(cfg):
    """The triangle budget as a number, or None."""
    value = cfg["target"]["triangle_budget"] if cfg else None
    return value if isinstance(value, int) else None

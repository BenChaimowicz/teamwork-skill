"""model-config.json: the decisions that shape a project, in one place.

    {"version": 1,
     "name": "knight",
     "subject": "character",
     "style": {"id": "low-poly-faceted", "notes": "flat shaded, painted planes"},
     "modular": {"enabled": true, "notes": ""},
     "target": {"engine": "godot 4", "format": "glb", "triangle_budget": 6000},
     "rig": {"rigged": true, "animation": "test poses only"},
     "skeletons": {
       "humanoid": {"naming": "godot-humanoid",
                    "bones": "body; hands: thumb, index, other three together; face: eyes, lids, brows, jaw",
                    "max_bones": "none", "max_influences": 4, "face": "bones",
                    "rest_pose": "reference pose", "across_variants": "same-bones", "notes": ""},
       "hound": {"naming": "free", "bones": "spine 4, tail 3, four legs of 3, head, jaw", ...}}}

A value of null means the user has not decided yet: ask, do not guess.
The engine and the skeletons are the project's own choice: any engine name,
any number of skeletons, any bones. In a modular project the variants are the
folders variants/<name>/ that hold a variant.py; the config does not list
them, and a variant names its skeleton with SKELETON = "<name>" in that file.
"""

import ast
import json
import os
import re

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
ACROSS_VARIANTS = {
    "same-bones": "variants on this skeleton have the same bone names and parents; joints follow each variant's proportions",
    "identical": "variants on this skeleton have the same bones in the same places",
    "free": "variants on this skeleton may differ in bones",
}
DEFAULT = {
    "version": 1,
    "name": None,
    "subject": None,
    "style": {"id": None, "notes": ""},
    "modular": {"enabled": None, "notes": ""},
    "target": {"engine": None, "format": None, "triangle_budget": None},
    "rig": {"rigged": None, "animation": None},
    "skeletons": {},
}
# one entry of "skeletons"
SKELETON = {
    "naming": None,            # a built-in profile, the path of a profile file, or "free"
    "bones": None,             # which parts get bones and how finely, in the user's words
    "max_bones": None,         # a whole number, or "none"
    "max_influences": None,    # bones allowed on one vertex
    "face": None,              # "bones", "shape keys" or "none"
    "rest_pose": None,
    "across_variants": None,   # modular projects: how far variants on this skeleton may differ
    "notes": "",
}
SKELETON_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
FREE = ("free", "none")        # naming values that mean: no convention to compare with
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
    cfg = _filled(data, DEFAULT)
    cfg["skeletons"] = {name: _filled(entry if isinstance(entry, dict) else {}, SKELETON)
                        for name, entry in cfg["skeletons"].items()}
    return cfg


def load_default():
    return json.loads(json.dumps(DEFAULT))


def new_skeleton():
    return dict(SKELETON)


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


def is_godot(cfg):
    return bool(cfg) and str(cfg["target"]["engine"] or "").strip().lower().startswith("godot")


def engine_check(cfg):
    """How the export gets checked in the project's engine, in words."""
    engine = cfg["target"]["engine"]
    if engine is None:
        return None
    if is_godot(cfg):
        return "godot_check.py opens the export in Godot and renders poses there"
    return ("no automated check for %r: export.py re-imports the file in Blender, and the user opens it in the "
            "engine and reports what they see" % engine)


# --- skeletons ---------------------------------------------------------------

def variant_skeleton(root, variant):
    """(stated, name): what variants/<variant>/variant.py assigns to SKELETON. The file is read, not run."""
    p = os.path.join(root, "variants", variant, "variant.py")
    try:
        with open(p, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError) as e:
        raise cli.ToolError("cannot read %s: %s" % (cli.host(p), e))
    found = (False, None)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SKELETON" for t in node.targets):
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                raise cli.ToolError("%s: SKELETON must be a plain string or None" % cli.host(p))
            if value is not None and not isinstance(value, str):
                raise cli.ToolError("%s: SKELETON must be a plain string or None" % cli.host(p))
            found = (True, value)
    return found


def skeleton_for(cfg, root, variant=None):
    """(name, entry) of the skeleton a model is built on, or (None, None) when it has none on record.

    A variant says so with SKELETON in its variant.py; without that line it gets the
    project's skeleton when there is exactly one."""
    known = (cfg or {}).get("skeletons") or {}
    stated, name = variant_skeleton(root, variant) if variant else (False, None)
    where = "variants/%s/variant.py" % variant
    if stated:
        if name is None:
            return None, None
        if name not in known:
            raise cli.ToolError('%s says SKELETON = "%s", which %s does not have. Skeletons: %s'
                                % (where, name, FILE, ", ".join(known) or "none yet (model_config.py --add-skeleton)"))
        return name, known[name]
    if len(known) == 1:
        name = next(iter(known))
        return name, known[name]
    if len(known) > 1:
        if variant:
            raise cli.ToolError('this project has %d skeletons (%s): say which one variant %s is built on with '
                                'SKELETON = "<name>" in %s (None for a variant without a rig)'
                                % (len(known), ", ".join(known), variant, where))
        raise cli.ToolError("%s lists %d skeletons (%s), but a single-model project builds one model on one "
                            "skeleton: keep one, or make the project modular with a variant per skeleton"
                            % (FILE, len(known), ", ".join(known)))
    return None, None


def undecided(cfg):
    """Dotted keys the user has not decided. Skeletons only count once the model is to be rigged,
    the rule between variants only for a modular project."""
    out = []
    for key in ("name", "subject"):
        if cfg[key] is None:
            out.append(key)
    if cfg["style"]["id"] is None:
        out.append("style.id")
    if cfg["modular"]["enabled"] is None:
        out.append("modular.enabled")
    for key in ("engine", "format", "triangle_budget"):
        if cfg["target"][key] is None:
            out.append("target." + key)
    if cfg["rig"]["rigged"] is None:
        out.append("rig.rigged")
    elif cfg["rig"]["rigged"]:
        if cfg["rig"]["animation"] is None:
            out.append("rig.animation")
        if not cfg["skeletons"]:
            out.append("skeletons")
        for name, entry in cfg["skeletons"].items():
            for key in SKELETON:
                if entry[key] is None and (key != "across_variants" or cfg["modular"]["enabled"]):
                    out.append("skeletons.%s.%s" % (name, key))
    return out


def problems(cfg, root):
    from . import rig
    out = []
    style = cfg["style"]["id"]
    if style is not None and style not in STYLES:
        out.append("style.id %r is not a known style. Known: %s" % (style, ", ".join(STYLES)))
    if cfg["subject"] is not None and cfg["subject"] not in SUBJECTS:
        out.append("subject %r is not one of: %s" % (cfg["subject"], ", ".join(SUBJECTS)))
    for key in ("modular.enabled", "rig.rigged"):
        a, b = key.split(".")
        if cfg[a][b] not in (None, True, False):
            out.append("%s must be true, false or null" % key)
    budget = cfg["target"]["triangle_budget"]
    if budget not in (None, "none") and not (isinstance(budget, int) and budget > 0):
        out.append('target.triangle_budget must be a positive whole number, "none" or null')
    for name, entry in cfg["skeletons"].items():
        key = "skeletons.%s." % name
        if not SKELETON_NAME.match(name):
            out.append("skeleton name %r must start with a letter and use letters, digits, - and _ only" % name)
        naming = entry["naming"]
        if naming is not None and naming not in FREE and naming not in rig.PROFILES:
            if not str(naming).endswith(".json"):
                out.append('%snaming must be a built-in profile (%s), the path of a profile file (.json) or "free"'
                           % (key, ", ".join(rig.PROFILES)))
            elif not os.path.isfile(os.path.join(root, str(naming))):
                out.append("%snaming: the profile file %s is not in the project yet" % (key, naming))
        rule = entry["across_variants"]
        if rule is not None and rule not in ACROSS_VARIANTS:
            out.append("%sacross_variants must be one of: %s" % (key, ", ".join(ACROSS_VARIANTS)))
        most = entry["max_bones"]
        if most not in (None, "none") and not (isinstance(most, int) and not isinstance(most, bool) and most > 0):
            out.append('%smax_bones must be a positive whole number, "none" or null' % key)
        per = entry["max_influences"]
        if per is not None and not (isinstance(per, int) and not isinstance(per, bool) and per > 0):
            out.append("%smax_influences must be a positive whole number or null" % key)
        strays = sorted(k for k in entry if k not in SKELETON)
        if strays:
            out.append("keys this toolkit does not know (kept, not used): %s" % ", ".join(key + k for k in strays))
    found = variants(root)
    if is_modular(cfg) and not found:
        out.append("the project is modular but has no variants/<name>/variant.py yet "
                   "(new_project.sh <dir> --variant <name>)")
    if found and not is_modular(cfg):
        out.append("variants/ holds %s but modular.enabled is not true" % ", ".join(found))
    if is_modular(cfg):
        for v in found:
            try:
                skeleton_for(cfg, root, v)
            except cli.ToolError as e:
                out.append(str(e))
    elif len(cfg["skeletons"]) > 1:
        out.append("%d skeletons in a single-model project: a model is built on one skeleton. Keep one, or make "
                   "the project modular with a variant per skeleton" % len(cfg["skeletons"]))
    unknown = sorted(k for k in cfg if k not in DEFAULT)
    for section, default in DEFAULT.items():
        if isinstance(default, dict) and section != "skeletons":
            unknown.extend("%s.%s" % (section, k) for k in sorted(cfg[section]) if k not in default)
    if unknown:
        out.append("keys this toolkit does not know (kept, not used): %s" % ", ".join(unknown))
    return out


def blocking(found):
    """The problems that stop a config from being saved: values of the wrong kind."""
    return [p for p in found if "is not a known style" in p or "is not one of" in p or " must " in p]


def reading(cfg):
    """Reference documents of the skill that match this config."""
    return ["references/" + doc for test, doc in _DOCS if test(cfg)]


def budget(cfg):
    """The triangle budget as a number, or None."""
    value = cfg["target"]["triangle_budget"] if cfg else None
    return value if isinstance(value, int) else None

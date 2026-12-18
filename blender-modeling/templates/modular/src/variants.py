"""Variants: several models built from one shared source.

A modular project keeps what every variant shares in src/ and what one variant
changes in variants/<name>/variant.py:

    PARTS = {"hat": None, "hair": "hair_short", "coat": "own:jacket"}
    OVERRIDES = {"MATERIALS": {"hair": {"color": (0.12, 0.10, 0.09)}}}
    SKELETON = "humanoid"          # only in a project with more than one skeleton

PARTS chooses, per slot, the component that builds it: a module of
src/components/, "own:<name>" for <name>.py in the variant's own folder, or
None to leave the slot empty. Slots a variant does not mention keep the
base's choice (PARTS in geometry.py).

SKELETON names the skeleton the variant is built on, for a project that has
several: main.py reads it as VARIANT.skeleton and builds that skeleton's rig.

OVERRIDES changes values of config.py. A dict is merged into the base's dict,
key by key; any other value replaces the base's. Apply them before importing
the modules that read config: main.py calls load() first for that reason.

The variant's reference/, output/, renders/ and progress.md live in its
folder. Nothing here depends on the blender-modeling skill.

    blender.sh src/main.py --variant <name>
"""

import importlib
import importlib.util
import os
import sys


class Variant:
    def __init__(self, name, folder, parts, skeleton=None):
        self.name = name
        self.dir = folder
        self.parts = parts
        self.skeleton = skeleton      # what variant.py says, or None

    def path(self, *parts):
        """A path in this variant's folder, e.g. path("output", "model.blend")."""
        return os.path.join(self.dir, *parts)


def names(root):
    base = os.path.join(root, "variants")
    return sorted(n for n in (os.listdir(base) if os.path.isdir(base) else [])
                  if os.path.isfile(os.path.join(base, n, "variant.py")))


def _asked():
    """The variant named on the command line (--variant NAME after Blender's --), else $BMK_VARIANT."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--variant" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--variant="):
            return a.split("=", 1)[1]
    return os.environ.get("BMK_VARIANT") or None


def merge(target, changes):
    """Merge a dict of changes into target, in place: dicts key by key, other values replaced."""
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            merge(target[key], value)
        else:
            target[key] = value


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load(root, config, name=None):
    """Read variants/<name>/variant.py and apply its OVERRIDES to the config module."""
    name = name or _asked()
    known = names(root)
    if not name:
        raise SystemExit("say which variant to build: blender.sh src/main.py --variant <name>. Variants: %s"
                         % (", ".join(known) or "none yet"))
    if name not in known:
        raise SystemExit("no variant %r. Variants: %s" % (name, ", ".join(known) or "none yet"))
    folder = os.path.join(root, "variants", name)
    spec = _module("variant_" + name, os.path.join(folder, "variant.py"))
    for key, value in dict(getattr(spec, "OVERRIDES", {})).items():
        if not hasattr(config, key):
            raise SystemExit("variant %s overrides config.%s, which the base config does not have" % (name, key))
        current = getattr(config, key)
        if isinstance(value, dict) and isinstance(current, dict):
            merge(current, value)
        else:
            setattr(config, key, value)
    return Variant(name, folder, dict(getattr(spec, "PARTS", {})), getattr(spec, "SKELETON", None))


def chosen(variant, base_parts):
    """{slot: choice} for this variant, in the base's build order."""
    unknown = sorted(set(variant.parts) - set(base_parts))
    if unknown:
        raise SystemExit("variant %s names slots the base does not have: %s. Slots: %s"
                         % (variant.name, ", ".join(unknown), ", ".join(base_parts)))
    return {slot: variant.parts.get(slot, default) for slot, default in base_parts.items()}


def build_parts(variant, base_parts, *args):
    """Build every filled slot in the base's order with build(*args). Returns {slot: what build returned}."""
    built = {}
    for slot, choice in chosen(variant, base_parts).items():
        if choice is None:
            continue
        if choice.startswith("own:"):
            module = _module("own_" + choice[4:], variant.path(choice[4:] + ".py"))
        else:
            module = importlib.import_module("components." + choice)
        built[slot] = module.build(*args)
    return built

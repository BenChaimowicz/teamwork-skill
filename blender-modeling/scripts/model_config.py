"""Show, check and edit a project's model-config.json.

  model_config.py                          show the config, what is undecided, what to read
  model_config.py --init                   create the file with every decision open
  model_config.py --set style.id=low-poly-faceted --set rig.rigged=true
  model_config.py --styles                 list the style ids

model-config.json records the decisions that shape a project: subject, style,
whether it is modular (several variants of one shared source), the target
engine and the rig choices. A value of null is a decision the user has not
made yet: ask them, then record the answer with --set. Values are JSON
(true, 6000, "godot"); text without quotes is taken as a string.

Needs only the Python standard library: run it with plain python3.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, modelconfig, paths  # noqa: E402


def build_parser():
    p = cli.parser("model_config", __doc__)
    p.add_argument("--init", action="store_true", help="create model-config.json if the project has none")
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="record a decision (repeatable)")
    p.add_argument("--styles", action="store_true", help="list the known style ids, subjects and skeleton rules")
    return p


def _assign(cfg, item):
    if "=" not in item:
        raise cli.UsageError("--set takes key=value, got %r" % item)
    key, raw = item.split("=", 1)
    try:
        value = json.loads(raw)
    except ValueError:
        value = raw
    parts = key.strip().split(".")
    node = cfg
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            raise cli.UsageError("no section %r in the config (key %s)" % (part, key))
        node = node[part]
    if parts[-1] not in node:
        raise cli.UsageError("no key %s in the config. Keys: %s" % (key, ", ".join(_keys(modelconfig.DEFAULT))))
    if isinstance(node[parts[-1]], dict):
        raise cli.UsageError("%s is a section: set one of its keys" % key)
    node[parts[-1]] = value


def _keys(d, prefix=""):
    out = []
    for k, v in d.items():
        out.extend(_keys(v, prefix + k + ".") if isinstance(v, dict) else [prefix + k])
    return out


def main(args):
    if args.styles:
        return {"styles": modelconfig.STYLES, "subjects": list(modelconfig.SUBJECTS),
                "skeleton_rules": modelconfig.SKELETON_RULES}
    proj = paths.Project(need_variant=False)
    cfg = proj.config
    if cfg is None:
        if not (args.init or args.set):
            raise cli.ToolError("no %s here: create it with --init, then ask the user for each undecided value"
                                % modelconfig.FILE)
        cfg = modelconfig.load_default()
    changed = bool(args.init and proj.config is None)
    for item in args.set:
        _assign(cfg, item)
        changed = True
    problems = modelconfig.problems(cfg, proj.root)
    if changed:
        blocking = [p for p in problems if "is not a known style" in p or "is not one of" in p or "must be" in p]
        if blocking:
            raise cli.ToolError("not saved: " + "; ".join(blocking))
        modelconfig.save(proj.root, cfg)
    undecided = modelconfig.undecided(cfg)
    result = {"file": modelconfig.FILE, "saved": changed, "config": cfg, "undecided": undecided}
    if modelconfig.is_modular(cfg):
        result["variants"] = modelconfig.variants(proj.root)
    result["read"] = modelconfig.reading(cfg)
    result["problems"] = problems
    if undecided:
        result["next"] = "ask the user about each undecided key, then record the answers with --set"
    return result


cli.run("model_config", build_parser, main)

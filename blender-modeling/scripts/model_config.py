"""Show, check and edit a project's model-config.json.

  model_config.py                          show the config, what is undecided, what to read
  model_config.py --init                   create the file with every decision open
  model_config.py --set style.id=low-poly-faceted --set rig.rigged=true
  model_config.py --add-skeleton humanoid  one entry per skeleton the project needs
  model_config.py --set skeletons.humanoid.naming=godot-humanoid
  model_config.py --remove-skeleton humanoid
  model_config.py --styles                 list the style ids and the other fixed values

model-config.json records the decisions that shape a project: subject, style,
whether it is modular (several variants of one shared source), the target
engine, and for a rigged project its skeletons. The engine is any name the
user gives; a project has as many skeletons as it needs, each with the bones
the user chose. A value of null is a decision the user has not made yet: ask
them, then record the answer with --set. Values are JSON (true, 6000,
"godot 4"); text without quotes is taken as a string.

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
    p.add_argument("--add-skeleton", action="append", default=[], metavar="NAME",
                   help="add a skeleton with every decision open (repeatable)")
    p.add_argument("--remove-skeleton", action="append", default=[], metavar="NAME", help="drop a skeleton's entry")
    p.add_argument("--styles", action="store_true",
                   help="list the style ids, subjects, built-in bone namings and rules between variants")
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
    if parts[0] == "skeletons":
        names = ", ".join(cfg["skeletons"]) or "none yet"
        if len(parts) != 3:
            raise cli.UsageError("set one value of one skeleton: skeletons.<name>.<key>=value. Skeletons: %s. Keys: %s"
                                 % (names, ", ".join(modelconfig.SKELETON)))
        if parts[1] not in cfg["skeletons"]:
            raise cli.UsageError("no skeleton %r (add it with --add-skeleton %s). Skeletons: %s"
                                 % (parts[1], parts[1], names))
        if parts[2] not in modelconfig.SKELETON:
            raise cli.UsageError("no key %s in a skeleton. Keys: %s" % (parts[2], ", ".join(modelconfig.SKELETON)))
        cfg["skeletons"][parts[1]][parts[2]] = value
        return
    node = cfg
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            raise cli.UsageError("no section %r in the config (key %s)" % (part, key))
        node = node[part]
    if parts[-1] not in node:
        raise cli.UsageError("no key %s in the config. Keys: %s" % (key, ", ".join(_keys(modelconfig.DEFAULT) + ["skeletons.<name>.<key>"])))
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
        from bmk import rig
        return {"styles": modelconfig.STYLES, "subjects": list(modelconfig.SUBJECTS),
                "engine": "any name: the user's choice",
                "skeleton_naming": {"built_in": list(rig.PROFILES), "profile_file": "a .json file of the project: "
                                    '{"bones": [[name, parent or null, required], ...]}', "free": "no convention"},
                "across_variants": modelconfig.ACROSS_VARIANTS}
    proj = paths.Project(need_variant=False)
    cfg = proj.config
    if cfg is None:
        if not (args.init or args.set or args.add_skeleton):
            raise cli.ToolError("no %s here: create it with --init, then ask the user for each undecided value"
                                % modelconfig.FILE)
        cfg = modelconfig.load_default()
    changed = bool(args.init and proj.config is None)
    for name in args.add_skeleton:
        if not modelconfig.SKELETON_NAME.match(name):
            raise cli.UsageError("a skeleton name starts with a letter and uses letters, digits, - and _ only: %r" % name)
        if name in cfg["skeletons"]:
            raise cli.UsageError("there is a skeleton %r already" % name)
        cfg["skeletons"][name] = modelconfig.new_skeleton()
        changed = True
    for name in args.remove_skeleton:
        if name not in cfg["skeletons"]:
            raise cli.UsageError("no skeleton %r. Skeletons: %s" % (name, ", ".join(cfg["skeletons"]) or "none"))
        del cfg["skeletons"][name]
        changed = True
    for item in args.set:
        _assign(cfg, item)
        changed = True
    problems = modelconfig.problems(cfg, proj.root)
    if changed:
        blocking = modelconfig.blocking(problems)
        if blocking:
            raise cli.ToolError("not saved: " + "; ".join(blocking))
        modelconfig.save(proj.root, cfg)
    undecided = modelconfig.undecided(cfg)
    result = {"file": modelconfig.FILE, "saved": changed, "config": cfg, "undecided": undecided}
    if modelconfig.is_modular(cfg):
        result["variants"] = modelconfig.variants(proj.root)
    check = modelconfig.engine_check(cfg)
    if check:
        result["engine_check"] = check
    result["read"] = modelconfig.reading(cfg)
    result["problems"] = problems
    if undecided:
        result["next"] = "ask the user about each undecided key, then record the answers with --set"
        if "skeletons" in undecided:
            result["next"] += ("; 'skeletons' means: ask how many skeletons the project needs and a name for each, "
                               "then --add-skeleton <name> for each")
    return result


cli.run("model_config", build_parser, main)

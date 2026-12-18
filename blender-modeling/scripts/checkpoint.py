"""Save, list and restore checkpoints of a modeling project.

  checkpoint.py save --label blockout-ok [--best] [--note "..."]
  checkpoint.py list
  checkpoint.py best [ID]         show the best checkpoint, or mark one as best
  checkpoint.py restore ID        bring src/ and the .blend back (saves the current state first)
  checkpoint.py prune --keep 8    delete old checkpoints and render history (never the best)

A checkpoint is a folder checkpoints/NNN-label/ holding src/, rig/,
model-config.json, the output .blend files, renders/latest/ and progress.md.
In a modular project it covers every variant: each one's own source, .blend,
latest renders and progress.md, beside the shared source. "Best" is tracked separately
from "latest", so a newer, worse state never replaces a better one.

Needs only the Python standard library: run it with plain python3 (or through
blender.sh, which also works).
"""

import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bmk import cli, modelconfig, paths  # noqa: E402

KEEP_FILES = ("progress.md",)                           # saved for the record, never restored
SHARED_DIRS = ("src", "rig")
SHARED_FILES = (modelconfig.FILE,)
NOT_SOURCE = ("reference", "output", "renders", "__pycache__")      # a variant's data folders


def build_parser():
    p = cli.parser("checkpoint", __doc__)
    p.add_argument("command", nargs="?", choices=("save", "list", "best", "restore", "prune"))
    p.add_argument("id", nargs="?", help="checkpoint number or folder name")
    p.add_argument("--label", default="checkpoint")
    p.add_argument("--note", default="")
    p.add_argument("--best", action="store_true", help="save: also mark this checkpoint as the best")
    p.add_argument("--keep", type=int, default=8, help="prune: how many recent checkpoints/iterations to keep")
    return p


def _index_path(proj):
    return proj.path("checkpoints", "index.json")


def _load(proj):
    try:
        with open(_index_path(proj), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"best": None, "checkpoints": []}


def _store(proj, index):
    os.makedirs(proj.path("checkpoints"), exist_ok=True)
    with open(_index_path(proj), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1)


def _find(index, ident):
    for c in index["checkpoints"]:
        if str(ident) in (str(c["n"]), "%03d" % c["n"], c["id"]):
            return c
    raise cli.ToolError("no checkpoint %r. Known: %s" % (ident, ", ".join(c["id"] for c in index["checkpoints"]) or "none"))


def _slug(text):
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in text.strip())
    return "-".join(p for p in out.split("-") if p)[:40] or "checkpoint"


def _units(proj):
    """(folder relative to the project root, absolute folder) of everything with its own output/ and
    renders/: the project itself, or each variant of a modular project."""
    if proj.modular:
        return [(os.path.join("variants", n), proj.path("variants", n)) for n in modelconfig.variants(proj.root)]
    return [("", proj.root)]


def _blends(folder):
    out = os.path.join(folder, "output")
    return sorted(f for f in (os.listdir(out) if os.path.isdir(out) else []) if f.lower().endswith(".blend"))


def _save(proj, index, label, note, best):
    units = _units(proj)
    blends = [os.path.join(rel, f).replace(os.sep, "/") for rel, folder in units for f in _blends(folder)]
    if not os.path.isdir(proj.path("src")) and not blends:
        raise cli.ToolError("nothing to checkpoint: no src/ and no output/*.blend under %s" % cli.host(proj.root))
    n = (index["checkpoints"][-1]["n"] + 1) if index["checkpoints"] else 1
    ident = "%03d-%s" % (n, _slug(label))
    dest = proj.path("checkpoints", ident)
    os.makedirs(dest)
    junk = shutil.ignore_patterns("__pycache__", "*.pyc")
    for shared in SHARED_DIRS:                          # rig/: the test poses of a rigged model are source too
        if os.path.isdir(proj.path(shared)):
            shutil.copytree(proj.path(shared), os.path.join(dest, shared), ignore=junk)
    for f in SHARED_FILES:
        if os.path.isfile(proj.path(f)):
            shutil.copy2(proj.path(f), os.path.join(dest, f))
    for rel, folder in units:
        to = os.path.join(dest, rel)
        os.makedirs(to, exist_ok=True)
        if rel:                                         # a variant's own source: everything but its data folders
            for item in sorted(os.listdir(folder)):
                if item in NOT_SOURCE or item in KEEP_FILES:
                    continue
                src = os.path.join(folder, item)
                if os.path.isdir(src):
                    shutil.copytree(src, os.path.join(to, item), ignore=junk)
                else:
                    shutil.copy2(src, os.path.join(to, item))
        files = _blends(folder)
        if files:
            os.makedirs(os.path.join(to, "output"))
            for f in files:
                shutil.copy2(os.path.join(folder, "output", f), os.path.join(to, "output", f))
        latest = os.path.join(folder, "renders", "latest")
        if os.path.isdir(latest):
            shutil.copytree(latest, os.path.join(to, "renders"))
        for f in KEEP_FILES:
            if os.path.isfile(os.path.join(folder, f)):
                shutil.copy2(os.path.join(folder, f), os.path.join(to, f))
    entry = {"n": n, "id": ident, "label": label, "note": note, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
             "blends": blends}
    index["checkpoints"].append(entry)
    if best:
        index["best"] = ident
    _store(proj, index)
    return entry


def _same_layout(proj, src_dir):
    was_modular = os.path.isdir(os.path.join(src_dir, "variants"))
    if was_modular != proj.modular:
        raise cli.ToolError("this checkpoint was saved when the project was %s, and it is %s now. Its files are "
                            "in %s: copy what you need by hand" % ("modular" if was_modular else "not modular",
                            "modular" if proj.modular else "not modular", cli.host(src_dir)))


def _restore(proj, src_dir):
    """Bring the shared source and every unit's own files and .blend back. Returns what was restored."""
    was_modular = os.path.isdir(os.path.join(src_dir, "variants"))
    restored = []
    for shared in SHARED_DIRS:
        if os.path.isdir(os.path.join(src_dir, shared)):
            if os.path.isdir(proj.path(shared)):
                shutil.rmtree(proj.path(shared))
            shutil.copytree(os.path.join(src_dir, shared), proj.path(shared))
            restored.append(shared + "/")
    for f in SHARED_FILES:
        if os.path.isfile(os.path.join(src_dir, f)):
            shutil.copy2(os.path.join(src_dir, f), proj.path(f))
            restored.append(f)
    names = sorted(os.listdir(os.path.join(src_dir, "variants"))) if was_modular else [""]
    for name in names:
        rel = os.path.join("variants", name) if name else ""
        saved, folder = os.path.join(src_dir, rel), os.path.join(proj.root, rel)
        os.makedirs(folder, exist_ok=True)
        if rel:
            for item in sorted(os.listdir(folder)):     # the variant's own source is replaced, its data kept
                if item not in NOT_SOURCE and item not in KEEP_FILES:
                    old = os.path.join(folder, item)
                    shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
            for item in sorted(os.listdir(saved)):
                if item in NOT_SOURCE or item in KEEP_FILES:
                    continue
                src = os.path.join(saved, item)
                if os.path.isdir(src):
                    shutil.copytree(src, os.path.join(folder, item))
                else:
                    shutil.copy2(src, os.path.join(folder, item))
            restored.append(rel.replace(os.sep, "/") + "/ (source)")
        out_dir = os.path.join(saved, "output")
        if os.path.isdir(out_dir):
            os.makedirs(os.path.join(folder, "output"), exist_ok=True)
            for f in sorted(os.listdir(out_dir)):
                shutil.copy2(os.path.join(out_dir, f), os.path.join(folder, "output", f))
                restored.append(os.path.join(rel, "output", f).replace(os.sep, "/"))
    return restored


def _public(proj, index, c):
    return {"id": c["id"], "time": c["time"], "note": c.get("note", ""), "best": index.get("best") == c["id"],
            "path": cli.host(proj.path("checkpoints", c["id"]))}


def main(args):
    proj = paths.Project(need_variant=False)            # a checkpoint covers the whole project
    index = _load(proj)
    cmd = args.command
    if not cmd:
        raise cli.UsageError("give a command: save, list, best, restore or prune")

    if cmd == "save":
        entry = _save(proj, index, args.label, args.note, args.best)
        return {"saved": _public(proj, index, entry), "best": index.get("best")}

    if cmd == "list":
        return {"best": index.get("best"), "checkpoints": [_public(proj, index, c) for c in index["checkpoints"]]}

    if cmd == "best":
        if args.id:
            index["best"] = _find(index, args.id)["id"]
            _store(proj, index)
        if not index.get("best"):
            return {"best": None, "note": "no checkpoint is marked best yet"}
        return {"best": _public(proj, index, _find(index, index["best"]))}

    if cmd == "restore":
        if not args.id:
            raise cli.UsageError("restore needs a checkpoint id")
        target = _find(index, args.id)
        src_dir = proj.path("checkpoints", target["id"])
        if not os.path.isdir(src_dir):
            raise cli.ToolError("checkpoint folder is missing: %s" % cli.host(src_dir))
        _same_layout(proj, src_dir)
        backup = _save(proj, index, "before-restore-%03d" % target["n"], "automatic, before restoring " + target["id"], False)
        restored = _restore(proj, src_dir)
        return {"restored": target["id"], "files": restored, "previous_state_saved_as": backup["id"],
                "note": "renders/latest still shows the state before the restore; render again"}

    if cmd == "prune":
        keep = max(1, args.keep)
        removed = []
        victims = [c for c in index["checkpoints"][:-keep] if c["id"] != index.get("best")]
        for c in victims:
            shutil.rmtree(proj.path("checkpoints", c["id"]), ignore_errors=True)
            removed.append(c["id"])
        index["checkpoints"] = [c for c in index["checkpoints"] if c["id"] not in removed]
        _store(proj, index)
        dropped = []
        for _, folder in _units(proj):
            history = os.path.join(folder, "renders", "history")
            hist = sorted(d for d in (os.listdir(history) if os.path.isdir(history) else [])
                          if d.isdigit() and os.path.isdir(os.path.join(history, d)))
            for d in hist[:-keep]:
                shutil.rmtree(os.path.join(history, d), ignore_errors=True)
                dropped.append(d)
        return {"removed_checkpoints": removed, "removed_history_iterations": len(dropped),
                "kept_best": index.get("best")}


cli.run("checkpoint", build_parser, main)

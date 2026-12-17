"""Save, list and restore checkpoints of a modeling project.

  checkpoint.py save --label blockout-ok [--best] [--note "..."]
  checkpoint.py list
  checkpoint.py best [ID]         show the best checkpoint, or mark one as best
  checkpoint.py restore ID        bring src/ and the .blend back (saves the current state first)
  checkpoint.py prune --keep 8    delete old checkpoints and render history (never the best)

A checkpoint is a folder checkpoints/NNN-label/ holding src/, the output
.blend files, renders/latest/ and progress.md. "Best" is tracked separately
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
from bmk import cli, paths  # noqa: E402

KEEP_FILES = ("progress.md",)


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


def _save(proj, index, label, note, best):
    blends = sorted(f for f in (os.listdir(proj.path("output")) if os.path.isdir(proj.path("output")) else [])
                    if f.lower().endswith(".blend"))
    if not os.path.isdir(proj.path("src")) and not blends:
        raise cli.ToolError("nothing to checkpoint: no src/ and no output/*.blend under %s" % cli.host(proj.root))
    n = (index["checkpoints"][-1]["n"] + 1) if index["checkpoints"] else 1
    ident = "%03d-%s" % (n, _slug(label))
    dest = proj.path("checkpoints", ident)
    os.makedirs(dest)
    if os.path.isdir(proj.path("src")):
        shutil.copytree(proj.path("src"), os.path.join(dest, "src"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if blends:
        os.makedirs(os.path.join(dest, "output"))
        for f in blends:
            shutil.copy2(proj.path("output", f), os.path.join(dest, "output", f))
    if os.path.isdir(proj.latest):
        shutil.copytree(proj.latest, os.path.join(dest, "renders"))
    for f in KEEP_FILES:
        if os.path.isfile(proj.path(f)):
            shutil.copy2(proj.path(f), os.path.join(dest, f))
    entry = {"n": n, "id": ident, "label": label, "note": note, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
             "blends": blends}
    index["checkpoints"].append(entry)
    if best:
        index["best"] = ident
    _store(proj, index)
    return entry


def _public(proj, index, c):
    return {"id": c["id"], "time": c["time"], "note": c.get("note", ""), "best": index.get("best") == c["id"],
            "path": cli.host(proj.path("checkpoints", c["id"]))}


def main(args):
    proj = paths.Project()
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
        backup = _save(proj, index, "before-restore-%03d" % target["n"], "automatic, before restoring " + target["id"], False)
        restored = []
        if os.path.isdir(os.path.join(src_dir, "src")):
            if os.path.isdir(proj.path("src")):
                shutil.rmtree(proj.path("src"))
            shutil.copytree(os.path.join(src_dir, "src"), proj.path("src"))
            restored.append("src/")
        out_dir = os.path.join(src_dir, "output")
        if os.path.isdir(out_dir):
            os.makedirs(proj.path("output"), exist_ok=True)
            for f in os.listdir(out_dir):
                shutil.copy2(os.path.join(out_dir, f), proj.path("output", f))
                restored.append("output/" + f)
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
        hist = sorted(d for d in (os.listdir(proj.history) if os.path.isdir(proj.history) else [])
                      if d.isdigit() and os.path.isdir(os.path.join(proj.history, d)))
        dropped = hist[:-keep]
        for d in dropped:
            shutil.rmtree(os.path.join(proj.history, d), ignore_errors=True)
        return {"removed_checkpoints": removed, "removed_history_iterations": len(dropped),
                "kept_best": index.get("best")}


cli.run("checkpoint", build_parser, main)

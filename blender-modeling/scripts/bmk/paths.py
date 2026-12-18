"""Project layout and numbered render history.

A project is the working directory. Renders go to renders/latest/<name>.png
and are copied to renders/history/<NNNN>/<name>.png, where NNNN counts the
distinct states of the .blend that have been rendered: a new number starts
whenever the .blend on disk has changed since the last render.

A modular project (model-config.json: modular.enabled) holds several variants
of one shared source. Each variant keeps its own reference/, output/, renders/
and progress.md under variants/<name>/; src/, rig/ and checkpoints/ are shared.
"""

import glob
import json
import os
import shutil
import time

from . import cli, modelconfig

REFERENCE_NAMES = ("original",)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".exr")


PER_VARIANT = ("reference", "output", "renders", "progress.md")


class Project:
    def __init__(self, root=None, variant=None, need_variant=True):
        """need_variant=False is for tools that work on the whole project (checkpoints, the config)."""
        self.root = os.path.abspath(root or os.getcwd())
        self.config = modelconfig.load(self.root)
        self.modular = modelconfig.is_modular(self.config)
        self.variant = None
        self.vroot = self.root
        name = variant or cli.VARIANT
        if self.modular:
            names = modelconfig.variants(self.root)
            if name:
                if name not in names:
                    raise cli.ToolError("no variant %r. Variants: %s" % (name, ", ".join(names) or "none yet"))
                self.variant = name
                self.vroot = os.path.join(self.root, "variants", name)
            elif need_variant:
                raise cli.ToolError("this is a modular project: say which variant with --variant <name>. Variants: %s"
                                    % (", ".join(names) or "none yet (new_project.sh <dir> --variant <name>)"))
        elif name:
            raise cli.ToolError("--variant %s was given, but %s does not say this project is modular"
                                % (name, modelconfig.FILE))

    def skeleton(self):
        """(name, entry) of the skeleton this model is built on in model-config.json, or (None, None)."""
        if not hasattr(self, "_skeleton"):
            self._skeleton = modelconfig.skeleton_for(self.config, self.root, self.variant)
        return self._skeleton

    def path(self, *parts):
        """A path in the project. reference/, output/, renders/ and progress.md belong to the variant."""
        base = self.vroot if parts and parts[0] in PER_VARIANT else self.root
        return os.path.join(base, *parts)

    def typed(self, path):
        """A path as the caller typed it. With a variant, a relative path that starts with
        reference/, output/ or renders/ means the variant's own folder of that name."""
        if path and self.variant and not os.path.isabs(str(path)):
            first = str(path).replace("\\", "/").split("/")[0]
            if first in PER_VARIANT:
                return os.path.join(self.vroot, str(path))
        return cli.resolve(path)

    @property
    def latest(self):
        return self.path("renders", "latest")

    @property
    def history(self):
        return self.path("renders", "history")

    def blend(self, arg=None):
        if arg:
            p = self.typed(arg)
            if not os.path.isfile(p):
                raise cli.ToolError("blend file not found: %s" % arg)
            return p
        p = self.path("output", "model.blend")
        if os.path.isfile(p):
            return p
        found = sorted(glob.glob(self.path("output", "*.blend")))
        if len(found) == 1:
            return found[0]
        raise cli.ToolError(
            "no .blend to work on: expected output/model.blend under %s. "
            "Build the project first (blender.sh src/main.py%s) or pass --blend."
            % (cli.host(self.vroot), (" --variant " + self.variant) if self.variant else ""))

    def reference_image(self, arg=None, required=False):
        if arg:
            p = self.typed(arg)
            if not os.path.isfile(p):
                raise cli.ToolError("reference image not found: %s" % arg)
            return p
        for stem in REFERENCE_NAMES:
            for ext in IMAGE_EXTS:
                p = self.path("reference", stem + ext)
                if os.path.isfile(p):
                    return p
        if required:
            raise cli.ToolError("no reference image: expected reference/original.<png|jpg|...> or pass --reference")
        return None

    # --- history -----------------------------------------------------------

    def _index_path(self):
        return os.path.join(self.history, "index.json")

    def _read_index(self):
        try:
            with open(self._index_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"iterations": []}

    def _write_index(self, index):
        os.makedirs(self.history, exist_ok=True)
        with open(self._index_path(), "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1)

    def iteration(self, blend_path=None):
        """Current iteration number, starting a new one if the .blend changed."""
        index = self._read_index()
        its = index["iterations"]
        if blend_path and os.path.isfile(blend_path):
            st = os.stat(blend_path)
            key = "%d:%d" % (st.st_mtime_ns, st.st_size)
            if not its or its[-1].get("blend_key") != key:
                its.append({"n": (its[-1]["n"] + 1) if its else 1, "blend_key": key,
                            "time": time.strftime("%Y-%m-%d %H:%M:%S"), "files": []})
                self._write_index(index)
        elif not its:
            its.append({"n": 1, "blend_key": None, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "files": []})
            self._write_index(index)
        return its[-1]["n"]

    def record(self, src_file, name, blend_path=None, history=True):
        """Copy a finished image into latest/ (and history/), return host paths."""
        os.makedirs(self.latest, exist_ok=True)
        dst = os.path.join(self.latest, name)
        if os.path.abspath(src_file) != os.path.abspath(dst):
            shutil.copyfile(src_file, dst)
        out = {"image": cli.host(dst)}
        if history:
            n = self.iteration(blend_path)
            hdir = os.path.join(self.history, "%04d" % n)
            os.makedirs(hdir, exist_ok=True)
            hdst = os.path.join(hdir, name)
            shutil.copyfile(dst, hdst)
            index = self._read_index()
            entry = index["iterations"][-1]
            if name not in entry["files"]:
                entry["files"].append(name)
                self._write_index(index)
            out["history"] = cli.host(hdst)
            out["iteration"] = n
        return out

    def history_files(self, name, last=None):
        """[(iteration, path)] for every iteration that holds `name`, oldest first."""
        out = []
        for d in sorted(glob.glob(os.path.join(self.history, "[0-9]" * 4))):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                out.append((int(os.path.basename(d)), p))
        return out[-last:] if last else out

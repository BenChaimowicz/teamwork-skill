"""Argument parsing, path translation and JSON results for toolkit scripts."""

import argparse
import json
import os
import re
import sys
import time
import traceback

IS_WIN = os.name == "nt"
VARIANT = os.environ.get("BMK_VARIANT") or None     # modular projects: the variant a tool works on
WSL_ROOT = os.environ.get("BMK_WSL_ROOT", "").rstrip("\\/")


def script_argv():
    """Arguments after the `--` that separates Blender's own from the script's."""
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def _join_negative_values(argv):
    """`--opt -0.3,1,2` -> `--opt=-0.3,1,2`, so a value that starts with a minus
    sign is not mistaken for another option."""
    out, i = [], 0
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else None
        if a.startswith("--") and "=" not in a and nxt is not None and re.match(r"^-\.?\d", nxt):
            out.append(a + "=" + nxt)
            i += 2
        else:
            out.append(a)
            i += 1
    return out


def resolve(path):
    """Turn a path as the caller typed it into one this process can open.

    Relative paths resolve against the working directory (the project root).
    When Windows Blender is driven from WSL, POSIX absolute paths are mapped
    to the drive (/mnt/c/...) or to the \\\\wsl.localhost UNC root.
    """
    if path is None:
        return None
    p = str(path)
    if IS_WIN and p.startswith("/"):
        m = re.match(r"^/mnt/([a-zA-Z])(/.*)?$", p)
        if m:
            return m.group(1).upper() + ":" + (m.group(2) or "/").replace("/", "\\")
        if WSL_ROOT:
            return WSL_ROOT + p.replace("/", "\\")
    return os.path.abspath(p)


def host(path):
    """Turn a path of this process into one the caller's shell can open.

    Paths inside the working directory come back relative with forward slashes.
    """
    if path is None:
        return None
    p = os.path.abspath(str(path))
    try:
        rel = os.path.relpath(p, os.getcwd())
    except ValueError:
        rel = None
    if rel is not None and not rel.startswith(".."):
        return rel.replace("\\", "/")
    if IS_WIN and WSL_ROOT:
        if p.lower().startswith(WSL_ROOT.lower()):
            return p[len(WSL_ROOT):].replace("\\", "/")
        m = re.match(r"^([a-zA-Z]):\\(.*)$", p)
        if m:
            return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/"))
    return p


def rnd(x, n=4):
    """Round floats (and containers of them) so results stay compact."""
    if isinstance(x, float):
        return round(x, n)
    if isinstance(x, (list, tuple)):
        return [rnd(v, n) for v in x]
    if isinstance(x, dict):
        return {k: rnd(v, n) for k, v in x.items()}
    try:
        import numpy as np
        if isinstance(x, np.floating):
            return round(float(x), n)
        if isinstance(x, np.integer):
            return int(x)
        if isinstance(x, np.bool_):
            return bool(x)
    except ImportError:
        pass
    if hasattr(x, "__len__") and hasattr(x, "__getitem__") and not isinstance(x, str):
        return [rnd(v, n) for v in x]  # mathutils.Vector and friends
    return x


def dumps(result):
    text = json.dumps(rnd(result), indent=1, default=str)
    # Collapse lists of scalars onto one line.
    text = re.sub(
        r"\[\s+([^\[\]{}]*?)\s+\]",
        lambda m: "[" + re.sub(r"\s*\n\s*", " ", m.group(1)) + "]",
        text,
    )

    # Collapse small leaf objects (table rows) onto one line too.
    def leaf(m):
        flat = "{" + re.sub(r"\s*\n\s*", " ", m.group(1)) + "}"
        return flat if len(flat) <= 420 else m.group(0)
    return re.sub(r"\{\s+([^{}]*?)\s+\}", leaf, text)


def emit(result):
    text = result if isinstance(result, str) else dumps(result)
    target = os.environ.get("BMK_RESULT_FILE")
    if target:
        with open(target, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError("%s (run the script with --help for its options)" % message)


class UsageError(Exception):
    pass


class ToolError(Exception):
    """A failure the caller can act on; reported without a traceback."""


def parser(tool, description):
    p = _Parser(prog=tool, description=description, add_help=False,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-h", "--help", action="store_true", help="show this help")
    p.add_argument("--variant", help="modular projects: the variant to work on (variants/<name>/)")
    return p


def csv(value):
    return [v.strip() for v in value.split(",") if v.strip()] if value else []


def floats(value, n=None):
    vals = [float(v) for v in csv(value)]
    if n is not None and len(vals) != n:
        raise UsageError("expected %d comma-separated numbers, got %r" % (n, value))
    return vals


def run(tool, build_parser, main):
    """Parse arguments, run `main(args)`, emit its dict, set the exit code."""
    started = time.time()
    try:
        p = build_parser()
        args = p.parse_args(_join_negative_values(script_argv()))
        if args.help:
            emit(p.format_help())
            return
        global VARIANT
        if getattr(args, "variant", None):
            VARIANT = args.variant
        result = main(args) or {}
        out = {"ok": True, "tool": tool}
        out.update(result)
        out["seconds"] = round(time.time() - started, 1)
        emit(out)
    except UsageError as e:
        emit({"ok": False, "tool": tool, "error": "usage: %s" % e})
        sys.exit(2)
    except ToolError as e:
        emit({"ok": False, "tool": tool, "error": str(e)})
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - report everything as a result
        tb = traceback.format_exc().strip().splitlines()
        emit({"ok": False, "tool": tool, "error": "%s: %s" % (type(e).__name__, e),
              "traceback": tb[-8:]})
        sys.exit(1)

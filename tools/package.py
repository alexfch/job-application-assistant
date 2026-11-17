#!/usr/bin/env python3
"""Build the distributable .plugin file.

  python3 tools/package.py [--out PATH] [--with-dev]

Leaves out the author-only folders (tests/, evals/, tools/) and clutter (__pycache__, .DS_Store,
eval results) so the person you share the plugin with gets only what runs. --with-dev keeps
everything, for sharing the whole project.
"""
import argparse
import json
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV_DIRS = {"tests", "evals", "tools"}
CLUTTER_DIRS = {"__pycache__", ".git", ".pytest_cache"}
CLUTTER_FILES = {".DS_Store"}


def plugin_files(root=ROOT, with_dev=False):
    """Relative paths of every file that belongs in the package."""
    out = []
    for folder, dirs, files in os.walk(root):
        rel = os.path.relpath(folder, root)
        top = rel.split(os.sep)[0]
        dirs[:] = sorted(d for d in dirs if d not in CLUTTER_DIRS)
        if not with_dev and top in DEV_DIRS:
            dirs[:] = []
            continue
        if with_dev and rel.startswith(os.path.join("evals", "results")):
            continue
        for name in sorted(files):
            if name in CLUTTER_FILES or name.endswith(".pyc") or name.endswith(".plugin"):
                continue
            out.append(os.path.normpath(os.path.join(rel, name)))
    return out


def build(out_path, root=ROOT, with_dev=False):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)
    files = plugin_files(root, with_dev)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(os.path.join(root, rel), rel)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out")
    parser.add_argument("--with-dev", action="store_true")
    args = parser.parse_args()
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
        name = json.load(fh)["name"]
    out = args.out or os.path.join(ROOT, "dist", name + ".plugin")
    files = build(out, ROOT, args.with_dev)
    print("%d files -> %s" % (len(files), out))


if __name__ == "__main__":
    main()

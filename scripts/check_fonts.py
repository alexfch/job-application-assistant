#!/usr/bin/env python3
"""Font-rendering pre-flight for the CV pipeline.

LibreOffice's headless mode on macOS does not reliably pick up the system font
folders through fontconfig, so a CV's real font (e.g. Helvetica) can silently
render as a generic LibreOffice fallback (e.g. Linux Libertine) in the exported
PDF, changing the page count the `cv-tailor` fit-check loop relies on, and the
`fc-list` check it runs is wrong in the same way, for the same reason.

`probe` renders a one-line test document in a given font through `soffice` and
reports, via `pdffonts`, which font actually came out the other end - with or
without a candidate `FONTCONFIG_FILE`. `write-fontconfig` generates that file
for macOS's standard font locations. `set-env` records one environment
variable in a Claude Code settings JSON file without disturbing anything else
already in it.

Standard library only (matches scripts/pipeline.py).

Commands
  probe            --font NAME [--fontconfig-file PATH]   render & inspect
  write-fontconfig --path PATH                              write the macOS fonts.conf
  set-env          --settings PATH --key K --value V        merge one env var into a settings json
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile

MACOS_FONTCONFIG = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>/System/Library/Fonts</dir>
  <dir>/System/Library/Fonts/Supplemental</dir>
  <dir>/Library/Fonts</dir>
  <dir>{home}/Library/Fonts</dir>
  <cachedir>{home}/.cache/fontconfig</cachedir>
</fontconfig>
"""


def build_rtf(font_name):
    """A minimal, valid RTF file that asks for one specific font by name -
    simpler than constructing a .docx, and soffice reads it the same way."""
    safe = font_name.replace("\\", "").replace("{", "").replace("}", "")
    return "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 %s;}}\\f0\\fs48 Font check}" % safe


def probe(font_name, fontconfig_file=None):
    result = {"platform": platform.system(), "requested": font_name}
    if shutil.which("soffice") is None:
        result["error"] = "soffice not found"
        return result
    if shutil.which("pdffonts") is None:
        result["error"] = "pdffonts not found (brew install poppler)"
        return result
    env = dict(os.environ)
    if fontconfig_file:
        env["FONTCONFIG_FILE"] = fontconfig_file
        result["fontconfig_file"] = fontconfig_file
    with tempfile.TemporaryDirectory() as tmp:
        rtf_path = os.path.join(tmp, "probe.rtf")
        with open(rtf_path, "w", encoding="utf-8") as fh:
            fh.write(build_rtf(font_name))
        convert = subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf", "--outdir", tmp, rtf_path],
            env=env, capture_output=True, text=True, timeout=60,
        )
        pdf_path = os.path.join(tmp, "probe.pdf")
        if convert.returncode != 0 or not os.path.exists(pdf_path):
            result["error"] = "soffice conversion failed: %s" % convert.stderr.strip()
            return result
        listed = subprocess.run(["pdffonts", pdf_path], capture_output=True, text=True, timeout=30)
    found = [line.split()[0] for line in listed.stdout.splitlines()[2:] if line.strip()]
    result["found"] = found
    result["matched"] = any(font_name.lower() in name.lower() for name in found)
    return result


def write_fontconfig(path):
    home = os.path.expanduser("~")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(MACOS_FONTCONFIG.format(home=home))
    return {"written": path}


def set_env(settings_path, key, value):
    """Merge one key into the settings json's top-level "env" object, leaving
    every other key (permissions, hooks, ...) exactly as found."""
    data = {}
    if os.path.exists(settings_path):
        with open(settings_path, encoding="utf-8") as fh:
            text = fh.read().strip()
        data = json.loads(text) if text else {}
    data.setdefault("env", {})
    data["env"][key] = value
    os.makedirs(os.path.dirname(os.path.abspath(settings_path)), exist_ok=True)
    with open(settings_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    return {"settings": settings_path, "env": data["env"]}


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe")
    p.add_argument("--font", default="Helvetica")
    p.add_argument("--fontconfig-file", default=None)

    p = sub.add_parser("write-fontconfig")
    p.add_argument("--path", required=True)

    p = sub.add_parser("set-env")
    p.add_argument("--settings", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--value", required=True)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.cmd == "probe":
        print(json.dumps(probe(args.font, args.fontconfig_file), indent=2))
    elif args.cmd == "write-fontconfig":
        print(json.dumps(write_fontconfig(args.path), indent=2))
    elif args.cmd == "set-env":
        print(json.dumps(set_env(args.settings, args.key, args.value), indent=2))


if __name__ == "__main__":
    sys.exit(main())

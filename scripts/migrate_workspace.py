#!/usr/bin/env python3
"""Move a job-application workspace from the flat layout (before 0.7.0) to the grouped one.

  <workspace>/*base-cv.docx, tailoring-rules.md, handoff-template.md,
              job-market-overview.md, tracker.csv          -> tailored-resumes/
  <workspace>/<Company>/<Position>/                        -> tailored-resumes/<Company>/<Position>/
  <workspace>/experience-collection.md                     -> experience-collection/experience-evidence.md
  <workspace>/absent-experience.md, open-interview-questions.md -> experience-collection/
  <workspace>/experience/                                  -> experience-collection/engagement/

It also creates personas/, points the default paths in config.yaml at the new places, rewrites the
posting paths stored in tracker.csv and in .pipeline/*/state.json, and refreshes
config.schema.json and the generated README.md. Every file it rewrites is copied to
.pipeline/migration-backup-<time>/ first. Anything it does not recognise stays where it is.

Usage
  python3 -I migrate_workspace.py <workspace>           preview, changes nothing
  python3 -I migrate_workspace.py <workspace> --apply   do it

Safe to run again: on a migrated workspace it reports that there is nothing to do. If any
destination already exists it reports the conflicts and changes nothing. Standard library only.
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys
from datetime import datetime

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(PLUGIN, "skills", "setup", "references", "workspace-template")
SCHEMA = os.path.join(PLUGIN, "schemas", "config.schema.json")

POSTINGS = "tailored-resumes"
EVIDENCE = "experience-collection"
ENGAGEMENT = EVIDENCE + "/engagement"
# config key -> (old default, new default). A file whose key holds any other value was placed by
# the user on purpose: it is not moved and the key is not rewritten.
CONFIGURED = {
    "experience_collection_path": ("experience-collection.md", EVIDENCE + "/experience-evidence.md"),
    "absent_experience_path": ("absent-experience.md", EVIDENCE + "/absent-experience.md"),
    "open_questions_path": ("open-interview-questions.md", EVIDENCE + "/open-interview-questions.md"),
    "tracker_file": ("tracker.csv", POSTINGS + "/tracker.csv"),
}
FIXED_FILES = ["tailoring-rules.md", "handoff-template.md", "job-market-overview.md"]
README_MARK = "Created by the job-application-assistant plugin"


def key_line(key):
    return re.compile(r"""(?m)^(?P<head>[ \t]+%s:[ \t]*)(?P<q>["']?)(?P<value>[^"'#\n]*?)(?P=q)(?P<tail>[ \t]*(?:#.*)?)$"""
                      % re.escape(key))


def read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def is_company_dir(path):
    """A root folder is a company folder when a posting folder inside it has a handoff.md header."""
    for posting in os.listdir(path):
        handoff = os.path.join(path, posting, "handoff.md")
        if os.path.isfile(handoff):
            head = read(handoff)
            if head.startswith("---") and re.search(r"(?m)^url: \S", head) and re.search(r"(?m)^processed: \S", head):
                return True
    return False


def plan(workspace):
    """[(source, destination)], relative to the workspace, for everything still in the old place."""
    config_path = os.path.join(workspace, "config.yaml")
    config = read(config_path) if os.path.isfile(config_path) else ""
    moves = []
    for key, (old, new) in CONFIGURED.items():
        match = key_line(key).search(config)
        value = match.group("value") if match else old
        if value == old and os.path.isfile(os.path.join(workspace, old)):
            moves.append((old, new))
    for name in FIXED_FILES:
        if os.path.isfile(os.path.join(workspace, name)):
            moves.append((name, POSTINGS + "/" + name))
    for path in sorted(glob.glob(os.path.join(glob.escape(workspace), "*"))):
        name = os.path.basename(path)
        if os.path.isfile(path) and name.lower().endswith("base-cv.docx") and not name.startswith("~$"):
            moves.append((name, POSTINGS + "/" + name))
        elif os.path.isdir(path) and not os.path.islink(path) and name not in (POSTINGS, EVIDENCE, "personas"):
            if name == "experience":
                if os.path.isfile(os.path.join(path, "state.yaml")):
                    moves.append((name, ENGAGEMENT))
            elif is_company_dir(path):
                moves.append((name, POSTINGS + "/" + name))
    return moves


def conflicts_in(workspace, moves):
    out = []
    for parent in (POSTINGS, EVIDENCE):
        path = os.path.join(workspace, parent)
        if os.path.exists(path) and not os.path.isdir(path):
            out.append("%s exists and is not a folder" % parent)
    for source, dest in moves:
        if os.path.lexists(os.path.join(workspace, dest)):
            out.append("%s -> %s: the destination already exists" % (source, dest))
    return out


def path_rewriter(workspace, moves):
    """A function that maps one stored path (absolute or workspace-relative) to its new location."""
    roots = {os.path.abspath(workspace), os.path.realpath(workspace)}
    ordered = sorted(moves, key=lambda m: len(m[0]), reverse=True)

    def rewrite(value):
        for source, dest in ordered:
            for prefix in [r + os.sep for r in roots] + [""]:
                old = prefix + source
                if value == old or value.startswith(old + "/"):
                    return prefix + dest + value[len(old):]
        return value
    return rewrite


def rewrite_json(value, rewrite):
    if isinstance(value, str):
        # Only absolute paths: a relative-looking string in a ledger may be a company name.
        return rewrite(value) if os.path.isabs(value) else value
    if isinstance(value, list):
        return [rewrite_json(v, rewrite) for v in value]
    if isinstance(value, dict):
        return {k: rewrite_json(v, rewrite) for k, v in value.items()}
    return value


def rewrites(workspace, moves):
    """{relative path: new text} for every file whose content has to change. Reads only."""
    import csv
    import io
    out = {}
    rewrite = path_rewriter(workspace, moves)
    moved = {source for source, _ in moves}

    config_path = os.path.join(workspace, "config.yaml")
    if os.path.isfile(config_path):
        text = original = read(config_path)
        for key, (old, new) in CONFIGURED.items():
            text = key_line(key).sub(
                lambda m, old=old, new=new: m.group("head") + m.group("q") + new + m.group("q") + m.group("tail")
                if m.group("value") == old else m.group(0), text)
        if text != original:
            out["config.yaml"] = text

    if "tracker.csv" in moved:
        with open(os.path.join(workspace, "tracker.csv"), encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            fields, rows = reader.fieldnames, list(reader)
        if fields and "folder" in fields:
            changed = False
            for row in rows:
                new = rewrite(row["folder"]) if row["folder"] else row["folder"]
                changed = changed or new != row["folder"]
                row["folder"] = new
            if changed:
                buffer = io.StringIO()
                writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)
                out["tracker.csv"] = buffer.getvalue()

    for path in sorted(glob.glob(os.path.join(glob.escape(workspace), ".pipeline", "*", "state.json"))):
        try:
            state = json.loads(read(path))
        except ValueError:
            continue
        new = rewrite_json(state, rewrite)
        settings = new.get("settings") if isinstance(new, dict) else None
        if isinstance(settings, dict):
            for setting, key in (("tracker", "tracker_file"), ("open_questions", "open_questions_path")):
                if settings.get(setting) == CONFIGURED[key][0]:
                    settings[setting] = CONFIGURED[key][1]
        if new != state:
            out[os.path.relpath(path, workspace)] = json.dumps(new, indent=2)

    for name, source in (("config.schema.json", SCHEMA), ("README.md", os.path.join(TEMPLATE, "README.md"))):
        path = os.path.join(workspace, name)
        if not os.path.isfile(path):
            continue
        current, fresh = read(path), read(source)
        if current != fresh and (name != "README.md" or README_MARK in current):
            out[name] = fresh
    return out


def apply(workspace, moves, changed):
    backup = os.path.join(workspace, ".pipeline", "migration-backup-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(backup)
    for relative in changed:
        copy = os.path.join(backup, relative)
        os.makedirs(os.path.dirname(copy), exist_ok=True)
        shutil.copy2(os.path.join(workspace, relative), copy)
    with open(os.path.join(backup, "moves.json"), "w", encoding="utf-8") as fh:
        json.dump(moves, fh, indent=2)
    # Contents first, while every file is still at the path it was read from.
    for relative, text in changed.items():
        write(os.path.join(workspace, relative), text)
    for source, dest in moves:
        target = os.path.join(workspace, dest)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        os.rename(os.path.join(workspace, source), target)
    for folder in (POSTINGS, EVIDENCE, "personas"):
        os.makedirs(os.path.join(workspace, folder), exist_ok=True)
    return backup


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    workspace = os.path.abspath(args.workspace)
    if not os.path.isdir(workspace):
        raise SystemExit("not a folder: %s" % workspace)

    moves = plan(workspace)
    if not moves:
        print("up to date: nothing to migrate")
        return 0
    conflicts = conflicts_in(workspace, moves)
    if conflicts:
        print("cannot migrate, nothing was changed:")
        for line in conflicts:
            print("  " + line)
        return 2
    changed = rewrites(workspace, moves)

    companies = [s for s, d in moves if d == POSTINGS + "/" + s and os.path.isdir(os.path.join(workspace, s))]
    print("migration needed" if not args.apply else "migrating")
    for source, dest in moves:
        if source not in companies:
            print("  move    %s  ->  %s" % (source, dest))
    if companies:
        print("  move    %d company folders  ->  %s/" % (len(companies), POSTINGS))
    runs = [p for p in changed if p.startswith(".pipeline")]
    for relative in changed:
        if relative not in runs:
            print("  update  %s" % relative)
    if runs:
        print("  update  posting paths in %d saved run(s) under .pipeline/" % len(runs))
    if os.path.isfile(os.path.join(workspace, "handoff.md")):
        print("  note    handoff.md in the workspace root does not belong to any posting; it is left in place")

    if not args.apply:
        print("preview only; run again with --apply to make these changes")
        return 0
    backup = apply(workspace, moves, changed)
    print("done. Previous versions of the updated files are in %s" % os.path.relpath(backup, workspace))
    return 0


if __name__ == "__main__":
    sys.exit(main())

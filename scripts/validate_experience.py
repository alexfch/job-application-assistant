#!/usr/bin/env python3
"""Validate experience-collection.md (schema 2, also accepts schema 1 entries).

Usage: python3 validate_experience.py <path/to/experience-collection.md>
Prints "collection OK" and exits 0, or prints one problem per line and exits 1.
Fenced code blocks and HTML comments are ignored, so examples in them are not checked.
"""
import re
import sys

SECTIONS = ["Target roles", "Career timeline", "Skills inventory", "Entries", "Confirmed gaps"]
HEADING = re.compile(r"^### ((ROLE|EXP|GAP)-\d+)\s*·\s*(.+)$")
DATE = r"(\d{4}(-\d{2})?|present|unknown)"
PERIOD = re.compile(rf"^{DATE}\s+to\s+{DATE}$")
FIELD = re.compile(r"^- ([a-z_ ]+):\s*(.*)$")
SUBFIELD = re.compile(r"^\s{2,}- ([a-z0-9-]+):\s*(.+)$")
SKILL_ROW = re.compile(r"^\|\s*(SKL-\d+)\s*\|")
ROLE_KEY = re.compile(r"^- ([a-z0-9-]+)\s*·")

ENTRY_TYPES = {"accomplishment", "responsibility", "situation", "recognition", "side-activity"}
CONFIDENCE = {"documented", "recalled", "approximate"}
STATUS = {"active", "retired"}
REQUIRED = {
    "ROLE": ["status", "scope", "evidence"],
    "EXP": ["status", "type", "situation", "action", "result", "evidence", "confidence"],
    "EXP1": ["status", "situation", "action", "result"],
    "GAP": ["confirmed", "what is missing", "do not claim"],
}


def strip_ignored(lines):
    out, fenced, comment = [], False, False
    for line in lines:
        s = line.strip()
        if s.startswith("```"):
            fenced = not fenced
            out.append("")
            continue
        if not fenced and "<!--" in s:
            comment = "-->" not in s.split("<!--", 1)[1]
            out.append("" if "schema:" not in s else line)
            continue
        if comment:
            if "-->" in s:
                comment = False
            out.append("")
            continue
        out.append("" if fenced else line)
    return out


def main(path):
    with open(path, encoding="utf-8") as f:
        raw = f.read().splitlines()
    text = "\n".join(raw)
    schema = 2 if re.search(r"<!--\s*schema:\s*2\s*-->", text) else 1
    lines = strip_ignored(raw)
    errors = []

    found_sections = [(i, l[3:].strip()) for i, l in enumerate(lines) if l.startswith("## ")]
    if schema == 2:
        names = [n for _, n in found_sections]
        missing = [s for s in SECTIONS if s not in names]
        if missing:
            errors.append(f"missing sections: {', '.join(missing)}")
        order = [names.index(s) for s in SECTIONS if s in names]
        if order != sorted(order):
            errors.append("sections out of order; expected: " + ", ".join(SECTIONS))

    section = None
    items, current = [], None
    role_keys, skill_ids = set(), []
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].strip()
            current = None
            continue
        if section == "Target roles":
            m = ROLE_KEY.match(line)
            if m:
                role_keys.add(m.group(1))
        m = SKILL_ROW.match(line)
        if m:
            skill_ids.append((m.group(1), i))
        m = HEADING.match(line)
        if m:
            current = {"id": m.group(1), "kind": m.group(2), "line": i, "title": m.group(3), "fields": {}, "relevance": {}, "section": section}
            items.append(current)
            continue
        if line.startswith("### "):
            current = None
            if section in ("Career timeline", "Entries", "Confirmed gaps"):
                errors.append(f"line {i}: heading not in the ID format: {line.strip()}")
            continue
        if current is None:
            continue
        m = FIELD.match(line)
        if m:
            current["fields"][m.group(1).strip()] = (m.group(2).strip(), i)
            current["_last"] = m.group(1).strip()
            continue
        m = SUBFIELD.match(line)
        if m and current.get("_last") == "relevance":
            current["relevance"][m.group(1)] = m.group(2)

    seen = {}
    for sid, ln in skill_ids:
        if sid in seen:
            errors.append(f"line {ln}: duplicate {sid} (first at line {seen[sid]})")
        seen.setdefault(sid, ln)
    role_ids = {it["id"] for it in items if it["kind"] == "ROLE"}

    expected_section = {"ROLE": "Career timeline", "EXP": "Entries", "GAP": "Confirmed gaps"}
    for it in items:
        ln, kind, f = it["line"], it["kind"], it["fields"]
        if it["id"] in seen:
            errors.append(f"line {ln}: duplicate {it['id']} (first at line {seen[it['id']]})")
        seen.setdefault(it["id"], ln)
        if schema == 2 and it["section"] != expected_section[kind]:
            errors.append(f"line {ln}: {it['id']} is under '{it['section']}', expected '{expected_section[kind]}'")
        parts = [p.strip() for p in it["title"].split("·")]
        if kind in ("ROLE", "EXP"):
            if len(parts) != 3 or not PERIOD.match(parts[-1]):
                errors.append(f"line {ln}: {it['id']} heading must be '<employer> · <role> · <start> to <end>' (dates YYYY-MM, present or unknown)")
        req = REQUIRED["EXP" if kind == "EXP" and schema == 2 else "EXP1" if kind == "EXP" else kind]
        if kind == "ROLE" and schema == 1:
            req = []
        for field in req:
            if field not in f or not f[field][0]:
                errors.append(f"line {ln}: {it['id']} missing '{field}'")
        if "status" in f and f["status"][0] not in STATUS:
            errors.append(f"line {f['status'][1]}: {it['id']} status must be one of {sorted(STATUS)}")
        if kind == "EXP" and "type" in f and f["type"][0] not in ENTRY_TYPES:
            errors.append(f"line {f['type'][1]}: {it['id']} type must be one of {sorted(ENTRY_TYPES)}")
        if kind == "EXP" and "confidence" in f and f["confidence"][0] not in CONFIDENCE:
            errors.append(f"line {f['confidence'][1]}: {it['id']} confidence must be one of {sorted(CONFIDENCE)}")
        if kind == "EXP" and "role" in f:
            ref = f["role"][0]
            if ref != "none" and ref not in role_ids:
                errors.append(f"line {f['role'][1]}: {it['id']} refers to unknown {ref}")
        if kind == "EXP" and schema == 2 and f.get("status", ("",))[0] == "active" and role_keys:
            if not it["relevance"]:
                errors.append(f"line {ln}: {it['id']} has no relevance lines")
            for key in it["relevance"]:
                if key not in role_keys:
                    errors.append(f"line {ln}: {it['id']} relevance key '{key}' is not in Target roles")

    if errors:
        print("\n".join(errors))
        return 1
    entries = sum(1 for it in items if it["kind"] == "EXP")
    print(f"collection OK (schema {schema}; {len(role_ids)} roles, {entries} entries, {len(skill_ids)} skills, {sum(1 for it in items if it['kind'] == 'GAP')} gaps)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.strip())
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

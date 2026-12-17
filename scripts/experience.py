#!/usr/bin/env python3
"""Search the experience collection (experience-evidence.md) for the cv-tailor.

  experience.py gaps   <file>                  every Confirmed gap, in full
  experience.py search <file> -q "Elasticsearch, Elastic, Kibana" [-q "sprint planning, Scrum"] [--limit 8]
  experience.py show   <file> EXP-018 ROLE-04 SKL-003

`search` reads the full text of every role, entry, confirmed gap and skills row. Each -q is one
concern's terms, comma-separated; matching ignores case and starts at a word boundary ("Elastic"
finds "Elasticsearch"), and terms of up to three characters match whole words only ("AI" does not
find "aimed"). Retired items are left out. Fenced code blocks and HTML comments are ignored.
"""
import argparse
import re
import sys

from validate_experience import strip_ignored

HEADING = re.compile(r"^### ((?:ROLE|EXP|GAP)-\d+)\b")
SKILL_ROW = re.compile(r"^\|\s*(SKL-\d+)\s*\|")
RETIRED = re.compile(r"^- status:\s*retired\b", re.I)
LINES_PER_ITEM = 3
SNIPPET = 240


def parse(text):
    """Items in file order, as {id, title, lines}. A skills-table row is an item of its own."""
    items, current = [], None
    for line in strip_ignored(text.splitlines()):
        heading = HEADING.match(line)
        if heading:
            current = {"id": heading.group(1), "title": line[4:].strip(), "lines": [line]}
            items.append(current)
            continue
        if line.startswith(("## ", "### ")):
            current = None
            continue
        row = SKILL_ROW.match(line)
        if row:
            items.append({"id": row.group(1), "title": row.group(1), "lines": [line]})
        elif current is not None:
            current["lines"].append(line)
    return [i for i in items if not any(RETIRED.match(l) for l in i["lines"])]


def pattern(term):
    body = r"\s+".join(re.escape(word) for word in term.split())
    start = r"(?<!\w)" if term[0].isalnum() else ""
    end = r"(?!\w)" if len(term) <= 3 and term[-1].isalnum() else ""
    return re.compile(start + body + end, re.I)


def snippet(line, patterns):
    line = " ".join(line.split())
    if len(line) <= SNIPPET:
        return line
    first = min(m.start() for m in (p.search(line) for p in patterns) if m)
    begin = max(0, min(first - SNIPPET // 3, len(line) - SNIPPET))
    cut = line[begin:begin + SNIPPET]
    return ("..." if begin else "") + cut + ("..." if begin + SNIPPET < len(line) else "")


def search(items, terms, limit):
    patterns = {t: pattern(t) for t in terms}
    found = []
    for item in items:
        matched = {t for t, p in patterns.items() if any(p.search(l) for l in item["lines"])}
        if matched:
            found.append((item, matched))
    # A term found in few items says more than one found in many, so it weighs more.
    spread = {t: sum(t in matched for _, matched in found) for t in terms}
    found.sort(key=lambda pair: -sum(1 / spread[t] for t in pair[1]))

    out = ["## " + ", ".join(terms)]
    missing = [t for t in terms if not spread[t]]
    if missing:
        out.append("no match anywhere for: " + ", ".join(missing))
    for item, matched in found[:limit]:
        out.append(item["title"])
        hits = []
        for line in item["lines"]:
            if line.startswith("### "):
                continue
            here = [patterns[t] for t in matched if patterns[t].search(line)]
            if here:
                hits.append((len(here), snippet(line, here)))
        hits.sort(key=lambda hit: -hit[0])
        out += ["    " + text for _, text in hits[:LINES_PER_ITEM]]
        if len(hits) > LINES_PER_ITEM:
            out.append("    (+%d more matching lines)" % (len(hits) - LINES_PER_ITEM))
    rest = found[limit:]
    if rest:
        out.append("also matched: " + ", ".join(item["id"] for item, _ in rest))
    return "\n".join(out)


def body(item):
    return "\n".join(item["lines"]).rstrip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("gaps", "search", "show"):
        sub = commands.add_parser(name)
        sub.add_argument("file")
        if name == "search":
            sub.add_argument("-q", "--query", action="append", required=True)
            sub.add_argument("--limit", type=int, default=8)
        if name == "show":
            sub.add_argument("ids", nargs="+")
    args = parser.parse_args(argv)

    try:
        with open(args.file, encoding="utf-8") as fh:
            items = parse(fh.read())
    except OSError as exc:
        print("cannot read %s: %s" % (args.file, exc.strerror), file=sys.stderr)
        return 1

    if args.command == "gaps":
        gaps = [body(i) for i in items if i["id"].startswith("GAP-")]
        print("\n\n".join(gaps) if gaps else "no confirmed gaps in this collection")
    elif args.command == "show":
        by_id = {i["id"]: i for i in items}
        print("\n\n".join(body(by_id[i]) if i in by_id else "%s: not found, or retired" % i for i in args.ids))
    else:
        blocks = []
        for query in args.query:
            terms = list(dict.fromkeys(t.strip() for t in query.split(",") if t.strip()))
            if not terms:
                parser.error("empty --query")
            blocks.append(search(items, terms, args.limit))
        print("\n\n".join(blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())

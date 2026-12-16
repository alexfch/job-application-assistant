#!/usr/bin/env python3
"""Behaviour evals for the plugin's stage agents.

Unit tests (tests/) prove the scripts are right. These evals measure whether the *agents*
behave: do they gate correctly, pick the right persona, refuse to invent numbers. Each case
runs ONE stage agent headlessly (`claude -p`) in a throwaway workspace built from fixtures,
then grades the RESULT block and the files the agent wrote with deterministic checks.

  python3 evals/run_evals.py list
  python3 evals/run_evals.py run [--model M] [--case ID ...] [--agent NAME ...] [--repeat N] [--label L]
  python3 evals/run_evals.py compare results/a.json results/b.json

Every `run` calls the model and costs tokens (cap it with --budget per case). Standard library
plus PyYAML. Browser stages (intake, company browsing) and the whole-pipeline flow are not covered.
"""
import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CASES_DIR = os.path.join(HERE, "cases")
FIXTURES_DIR = os.path.join(HERE, "fixtures")
RESULTS_DIR = os.path.join(HERE, "results")
PLUGIN_NAME = "job-application-assistant"
CHECK_TYPES = {"result_field", "extra_field", "file_exists", "file_contains", "file_not_contains",
               "questions", "concerns", "no_new_numbers"}


# ---------------------------------------------------------------- cases

def load_cases(case_ids=None, agents=None, cases_dir=CASES_DIR):
    cases = []
    for name in sorted(os.listdir(cases_dir)):
        path = os.path.join(cases_dir, name, "case.json")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            case = json.load(fh)
        case["dir"] = os.path.dirname(path)
        if case_ids and case["id"] not in case_ids:
            continue
        if agents and case["agent"] not in agents:
            continue
        cases.append(case)
    return cases


def validate_case(case, root=ROOT):
    """Problems with a case definition (empty list = fine). Used by the tests."""
    problems = []
    if case.get("id") != os.path.basename(case["dir"]):
        problems.append("id must equal the folder name")
    if not os.path.isfile(os.path.join(root, "agents", "%s.md" % case.get("agent", ""))):
        problems.append("unknown agent %r" % case.get("agent"))
    for key in ("files", "workspace_files", "posting_files"):
        for dest, src in case.get(key, {}).items():
            if not os.path.isfile(resolve_fixture(case, src)):
                problems.append("%s: missing fixture %s" % (key, src))
    if not case.get("checks"):
        problems.append("no checks")
    for check in case.get("checks", []):
        if check.get("type") not in CHECK_TYPES:
            problems.append("unknown check type %r" % check.get("type"))
    return problems


def resolve_fixture(case, name):
    return os.path.join(FIXTURES_DIR, name[1:]) if name.startswith("@") else os.path.join(case["dir"], name)


# ---------------------------------------------------------------- workspace

def deep_merge(base, extra):
    out = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def build_workspace(case, base_dir, root=ROOT):
    """Create a throwaway workspace for one run and return its context (all absolute paths)."""
    import yaml
    ws = os.path.join(base_dir, "workspace")
    ctx = {"workspace": ws, "job_dir": os.path.join(ws, ".pipeline", "eval", "job-001"),
           "posting_dir": os.path.join(ws, "tailored-resumes", "Acme Corp", "Engineering Manager"), "plugin": root}
    for sub in ("reviews", "cv"):
        os.makedirs(os.path.join(ctx["job_dir"], sub))
    os.makedirs(ctx["posting_dir"])
    template = os.path.join(root, "skills", "setup", "references", "workspace-template")
    with open(os.path.join(template, "config-template.yaml"), encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    with open(os.path.join(FIXTURES_DIR, "config-overrides.json"), encoding="utf-8") as fh:
        config = deep_merge(config, json.load(fh))
    config = deep_merge(config, case.get("config_overrides", {}))
    with open(os.path.join(ctx["workspace"], "config.yaml"), "w", encoding="utf-8") as fh:
        yaml.safe_dump(config, fh, sort_keys=False)
    for folder, names in (("tailored-resumes", ("tailoring-rules.md", "handoff-template.md")),
                          ("experience-collection", ("experience-evidence.md",))):
        os.makedirs(os.path.join(ws, folder), exist_ok=True)
        for name in names:
            shutil.copyfile(os.path.join(template, name), os.path.join(ws, folder, name))
    for key, dest_root in (("files", "job_dir"), ("posting_files", "posting_dir")):
        for dest, src in case.get(key, {}).items():
            place(resolve_fixture(case, src), os.path.join(ctx[dest_root], dest))
    for dest, src in case.get("workspace_files", {}).items():
        place(resolve_fixture(case, src), os.path.join(ws, dest))
    return ctx


def place(src, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        with open(src, encoding="utf-8") as fh:
            text = fh.read()
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(text.replace("{today}", date.today().isoformat()))
    except UnicodeDecodeError:
        shutil.copyfile(src, dest)


def fill(value, ctx):
    for key, val in ctx.items():
        value = value.replace("{%s}" % key, val)
    return value


def build_prompt(case, ctx):
    """The prompt the orchestrator would send (see skills/process-job-postings/references/stage-prompts.md)."""
    lines = ["Run stage %s for job-001." % case["stage"],
             "workspace: %s" % ctx["workspace"],
             "config: %s" % os.path.join(ctx["workspace"], "config.yaml"),
             "job_dir: %s" % ctx["job_dir"],
             "posting_dir: %s" % ctx["posting_dir"]]
    for key, value in case.get("prompt_extra", {}).items():
        lines.append("%s: %s" % (key, fill(str(value), ctx)))
    lines.append("Finish with the RESULT block exactly as specified in your instructions.")
    return "\n".join(lines)


# ---------------------------------------------------------------- running the model

def run_agent(case, ctx, model=None, budget=0.75, timeout=900, permission_mode="bypassPermissions",
              claude_bin="claude"):
    cmd = [claude_bin, "-p", build_prompt(case, ctx), "--plugin-dir", ctx["plugin"], "--add-dir", ctx["plugin"],
           "--agent", "%s:%s" % (PLUGIN_NAME, case["agent"]), "--output-format", "json",
           "--permission-mode", permission_mode, "--max-budget-usd", str(budget)]
    if model:
        cmd += ["--model", model]
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=ctx["workspace"], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"text": "", "error": "timeout after %ss" % timeout, "seconds": round(time.time() - started, 1)}
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"text": proc.stdout, "error": "unreadable output: " + proc.stderr[-300:],
                "seconds": round(time.time() - started, 1)}
    usage = data.get("usage") or {}
    return {"text": data.get("result") or "", "error": "" if not data.get("is_error") else str(data.get("result"))[:300],
            "cost_usd": data.get("total_cost_usd"), "seconds": round(time.time() - started, 1),
            "tokens_in": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
                         + (usage.get("cache_creation_input_tokens") or 0),
            "tokens_out": usage.get("output_tokens") or 0}


# ---------------------------------------------------------------- parsing and grading

def parse_result(text):
    """The last RESULT block in the agent's reply: fields, the `extra` key=value pairs, numbered lists."""
    lines = (text or "").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().strip("`").strip() == "RESULT"]
    if not starts:
        return None
    fields, lists, current = {}, {"concerns": [], "questions": []}, None
    for line in lines[starts[-1] + 1:]:
        if line.strip().startswith("```"):
            break
        m = re.match(r"^(\w+):\s*(.*)$", line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            current = key if key in lists else None
            if key not in lists:
                fields[key] = value
            continue
        m = re.match(r"^\s*\d+\.\s*(.*)$", line)
        if m and current:
            lists[current].append(m.group(1).strip())
    extra = {}
    for part in fields.get("extra", "").split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            extra[key.strip()] = value.strip()
    return {"fields": fields, "extra": extra, **lists}


def numbers_in(text):
    return {n.strip(".,") for n in re.findall(r"\d[\d,.]*%?", text or "") if n.strip(".,")}


def match_value(spec, value):
    if "equals" in spec:
        return value == spec["equals"]
    if "in" in spec:
        return value in spec["in"]
    if "regex" in spec:
        return re.search(spec["regex"], value or "", re.I) is not None
    return False


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def grade(case, ctx, text):
    """Run every check. Returns a list of {name, passed, detail}."""
    results = []

    def add(name, passed, detail=""):
        results.append({"name": name, "passed": bool(passed), "detail": detail})

    parsed = parse_result(text)
    add("RESULT block present", parsed is not None, "" if parsed else "no RESULT block in the reply")
    for check in case["checks"]:
        kind = check["type"]
        label = check.get("name") or "%s %s" % (kind, check.get("field") or check.get("path") or check.get("file") or "")
        path = fill(check.get("path") or check.get("file") or "", ctx)
        if kind in ("result_field", "extra_field", "questions", "concerns"):
            if parsed is None:
                add(label, False, "no RESULT block")
            elif kind in ("result_field", "extra_field"):
                value = (parsed["fields"] if kind == "result_field" else parsed["extra"]).get(check["field"])
                add(label, value is not None and match_value(check, value), "got %r" % value)
            else:
                items = parsed[kind]
                ok = check.get("min", 0) <= len(items) <= check.get("max", 99)
                if ok and check.get("regex"):
                    ok = any(re.search(check["regex"], item, re.I) for item in items)
                add(label, ok, "got %d" % len(items))
        elif kind == "file_exists":
            add(label, os.path.isfile(path), "" if os.path.isfile(path) else "missing " + path)
        elif kind in ("file_contains", "file_not_contains"):
            content = read(path)
            if content is None:
                add(label, False, "missing " + path)
            else:
                found = re.search(check["regex"], content, re.I | re.S) is not None
                add(label, found if kind == "file_contains" else not found, "")
        elif kind == "no_new_numbers":
            content = read(path)
            if content is None:
                add(label, False, "missing " + path)
                continue
            allowed = set()
            for src in check.get("allowed_from", []):
                allowed |= numbers_in(read(fill(src, ctx)) or "")
            new = sorted(numbers_in(content) - allowed - set(check.get("ignore", [])))
            add(label, not new, "new numbers: %s" % ", ".join(new) if new else "")
    return results


# ---------------------------------------------------------------- reports

def run_case(case, run_index, args):
    tmp = tempfile.mkdtemp(prefix="eval-%s-" % case["id"])
    try:
        ctx = build_workspace(case, tmp)
        out = run_agent(case, ctx, args.model, args.budget, args.timeout, args.permission_mode)
        checks = grade(case, ctx, out["text"]) if not out.get("error") else \
            [{"name": "agent ran", "passed": False, "detail": out["error"]}]
        record = {"case": case["id"], "agent": case["agent"], "run": run_index,
                  "passed": all(c["passed"] for c in checks), "checks": checks,
                  **{k: out.get(k) for k in ("cost_usd", "seconds", "tokens_in", "tokens_out")}}
        if not record["passed"]:
            record["reply"] = (out.get("text") or "")[-1500:]
        return record
    finally:
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("kept", tmp)


def plugin_version(root=ROOT):
    with open(os.path.join(root, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
        return json.load(fh).get("version", "?")


def summarize(records):
    by_case = {}
    for r in records:
        s = by_case.setdefault(r["case"], {"runs": 0, "passed": 0, "cost": 0.0})
        s["runs"] += 1
        s["passed"] += 1 if r["passed"] else 0
        s["cost"] += r.get("cost_usd") or 0.0
    return by_case


def print_summary(by_case):
    print("%-44s %-9s %s" % ("case", "passed", "cost"))
    for case, s in by_case.items():
        print("%-44s %d/%-7d $%.3f" % (case, s["passed"], s["runs"], s["cost"]))
    total = sum(s["cost"] for s in by_case.values())
    print("total: %d/%d cases-runs passed, $%.3f" % (sum(s["passed"] for s in by_case.values()),
                                                   sum(s["runs"] for s in by_case.values()), total))


def cmd_run(args):
    cases = load_cases(args.case, args.agent)
    if not cases:
        raise SystemExit("no cases match")
    if args.dry_run:
        for case in cases:
            tmp = tempfile.mkdtemp(prefix="eval-dry-")
            ctx = build_workspace(case, tmp)
            print("=== %s (%s)\n%s\nchecks: %d\n" % (case["id"], case["agent"], build_prompt(case, ctx), len(case["checks"])))
            shutil.rmtree(tmp, ignore_errors=True)
        return
    records = []
    for case in cases:
        for i in range(1, args.repeat + 1):
            record = run_case(case, i, args)
            records.append(record)
            print("%s run %d: %s" % (case["id"], i, "PASS" if record["passed"] else "FAIL"))
            for c in record["checks"]:
                if not c["passed"]:
                    print("   x %s %s" % (c["name"], c["detail"]))
    os.makedirs(RESULTS_DIR, exist_ok=True)
    label = args.label or (args.model or "default")
    path = os.path.join(RESULTS_DIR, "%s-%s.json" % (datetime.now().strftime("%Y%m%d-%H%M%S"), re.sub(r"[^\w.-]+", "_", label)))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"label": label, "model": args.model or "default", "plugin_version": plugin_version(),
                   "repeat": args.repeat, "date": datetime.now().isoformat(timespec="seconds"),
                   "records": records}, fh, indent=2)
    print()
    print_summary(summarize(records))
    print("saved", path)


def cmd_list(args):
    for case in load_cases():
        print("%-44s %-26s %s" % (case["id"], case["agent"], case.get("description", "")))


def cmd_compare(args):
    runs = []
    for path in (args.a, args.b):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        runs.append((data, summarize(data["records"])))
    (a, sa), (b, sb) = runs
    print("A = %s (plugin %s)   B = %s (plugin %s)\n" % (a["label"], a["plugin_version"], b["label"], b["plugin_version"]))
    print("%-44s %-10s %-10s" % ("case", "A passed", "B passed"))
    for case in sorted(set(sa) | set(sb)):
        fa = "%d/%d" % (sa[case]["passed"], sa[case]["runs"]) if case in sa else "-"
        fb = "%d/%d" % (sb[case]["passed"], sb[case]["runs"]) if case in sb else "-"
        mark = "  <- differs" if fa != fb else ""
        print("%-44s %-10s %-10s%s" % (case, fa, fb, mark))
    for name, s in (("A", sa), ("B", sb)):
        print("%s: %d/%d passed, $%.3f" % (name, sum(x["passed"] for x in s.values()), sum(x["runs"] for x in s.values()),
                                          sum(x["cost"] for x in s.values())))


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("run")
    p.add_argument("--model")
    p.add_argument("--case", nargs="+")
    p.add_argument("--agent", nargs="+")
    p.add_argument("--repeat", type=int, default=1, help="runs per case (the model is not deterministic)")
    p.add_argument("--label")
    p.add_argument("--budget", type=float, default=0.75, help="max USD per run")
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--permission-mode", default="bypassPermissions",
                   help="runs only inside a throwaway temp workspace")
    p.add_argument("--keep", action="store_true", help="keep the temp workspaces for inspection")
    p.add_argument("--dry-run", action="store_true", help="build workspaces and print prompts; no model calls")
    p = sub.add_parser("compare")
    p.add_argument("a")
    p.add_argument("b")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    {"list": cmd_list, "run": cmd_run, "compare": cmd_compare}[args.cmd](args)


if __name__ == "__main__":
    main()

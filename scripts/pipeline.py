#!/usr/bin/env python3
"""Deterministic ledger and scheduler for the job-application pipeline.

The orchestrator skill (an LLM) calls this script instead of tracking state in
its head. It decides which (job, stage) task may start next, so that:

  * each job moves through its stages strictly in order;
  * a job never waits for other jobs to finish a stage (assembly-line flow);
  * each configured lane (browser / llm) never exceeds its concurrency limit. The "human"
    lane is deliberately left unconfigured (=unlimited): nothing is dispatched for it, so
    there is no real concurrency to cap, and capping it would stop more than one job's
    approval from surfacing at a time, defeating `approval_mode: batch`.

State lives in one JSON file. Standard library only.

Commands
  init     --state S --urls U [U ...] [--lanes browser=1,llm=4] [--stages a,b,c]
  next     --state S                    claim every task that may start now
  finish   --state S --job J --stage X --result done|gate_fail|needs_input|error [--note T]
  resolve  --state S --job J --stage X  [--note T]   blocked -> pending (after user input)
  retry    --state S --job J --stage X               error   -> pending
  append   --state S --job J --stages tailor#2,approval#2,review#2
  set      --state S --job J --key K --value V       store metadata (company, persona_id, ...)
  reopen   --state S --job J                         override a gate_fail and continue
  complete --state S --job J [--note T]              mark the whole job done
  recover  --state S                                 running -> pending (after an interrupted session)
  track    --file F --url U --set key=value ...      upsert one row in tracker.csv
  log      --file F --heading H --body B [--status S --outcome O]   append to an existing handoff file
  check-url      --workspace W --url U [--window 60]   already processed recently? (before any page is opened)
  posting-folder --workspace W --company C --position P --url U --from-dir D [--window 60]
                 duplicate check on the description, else create
                 tailored-resumes/<C>/<P>[ N]/ with handoff.md
  skip-rest --state S --job J                        skip all pending/blocked stages (before an early finalize)
  status   --state S [--json]
  advance  --state S [--hold J ...] < RESULT blocks
           record one or more agent RESULT blocks read from stdin (ledger, handoff line, posting
           folder, review loop, queued questions, tracker row), then claim what can start next.
           Uses the run settings given to `init` (--workspace and friends); the same flags on
           `advance` set or change them, for a run created before they existed.
"""
import argparse
import csv
import difflib
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

DEFAULT_STAGES = ["intake", "job_screen", "company", "recruiter_review", "hiring_manager", "profile", "review"]
LANE_OF = {
    "intake": "browser",
    "job_screen": "llm",
    "company": "browser",
    "recruiter_review": "llm",
    "recruiter_tailor": "llm",
    "recruiter_approval": "human",
    "hiring_manager": "llm",
    "profile": "llm",
    "review": "llm",
    "tailor": "llm",
    "approval": "human",
    "finalize": "llm",
}
DEFAULT_LANES = {"browser": 1, "llm": 4}
# The intake agent also runs the job screen, following these instructions (see claim_next).
SCREENING_RULES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents", "job-screener.md")
# "human" (approval) is intentionally absent: a lane with no configured limit is unbounded
# (see claim_next), so every job waiting on the user surfaces in the same `next` call.
TERMINAL_OK = ("done", "skipped")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lane_for(stage):
    return LANE_OF.get(stage.split("#")[0], "llm")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path, state):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    os.replace(tmp, path)


def new_stage(stage_id):
    return {"id": stage_id, "lane": lane_for(stage_id), "status": "pending", "result": None, "note": ""}


def init_state(urls, lanes=None, stages=None):
    stages = stages or DEFAULT_STAGES
    state = {"created": now(), "lanes": {**DEFAULT_LANES, **(lanes or {})}, "jobs": {}}
    for index, url in enumerate(urls, start=1):
        job_id = "job-%03d" % index
        state["jobs"][job_id] = {
            "url": url,
            "status": "active",
            "closed_reason": "",
            "meta": {},
            "stages": [new_stage(s) for s in stages],
        }
    return state


def find_stage(job, stage_id):
    for stage in job["stages"]:
        if stage["id"] == stage_id:
            return stage
    raise SystemExit("unknown stage %r for job" % stage_id)


def get_job(state, job_id):
    if job_id not in state["jobs"]:
        raise SystemExit("unknown job %r" % job_id)
    return state["jobs"][job_id]


def current_stage(job):
    """First stage that is not yet terminal-ok, or None."""
    for stage in job["stages"]:
        if stage["status"] not in TERMINAL_OK:
            return stage
    return None


def lane_usage(state):
    usage = {}
    for job in state["jobs"].values():
        for stage in job["stages"]:
            if stage["status"] == "running":
                usage[stage["lane"]] = usage.get(stage["lane"], 0) + 1
    return usage


def claim_next(state):
    """Claim every runnable task, respecting lane limits. Jobs are served FIFO,
    so older jobs finish before newer ones compete for the same lane. A lane with no
    configured limit (e.g. "human") is unbounded: every job ready for it is claimed."""
    usage = lane_usage(state)
    picked = []
    for job_id, job in state["jobs"].items():
        if job["status"] != "active":
            continue
        stage = current_stage(job)
        if stage is None or stage["status"] != "pending":
            continue
        limit = state["lanes"].get(stage["lane"])
        if limit is not None and usage.get(stage["lane"], 0) >= limit:
            continue
        stage["status"] = "running"
        stage["started"] = now()
        usage[stage["lane"]] = usage.get(stage["lane"], 0) + 1
        task = {"job": job_id, "stage": stage["id"], "lane": stage["lane"], "url": job["url"], "meta": job["meta"]}
        if stage["id"] == "intake" and screen_follows(job):
            task["screening_rules"] = SCREENING_RULES
        picked.append(task)
    return picked


def screen_follows(job):
    later = [s for s in job["stages"] if s["status"] not in TERMINAL_OK and s["id"] != "intake"]
    return bool(later) and later[0]["id"] == "job_screen" and later[0]["status"] == "pending"


def finish_stage(state, job_id, stage_id, result, note=""):
    job = get_job(state, job_id)
    stage = find_stage(job, stage_id)
    stage["note"] = note
    stage["finished"] = now()
    if result == "done":
        stage["status"], stage["result"] = "done", "done"
    elif result == "gate_fail":
        stage["status"], stage["result"] = "done", "gate_fail"
        job["status"] = "closed"
        job["closed_reason"] = "%s: %s" % (stage_id, note)
        for later in job["stages"]:
            if later["status"] == "pending":
                later["status"] = "skipped"
    elif result == "needs_input":
        stage["status"], stage["result"] = "blocked", "needs_input"
    elif result == "error":
        stage["status"], stage["result"] = "error", "error"
    else:
        raise SystemExit("bad result %r" % result)


def resolve_stage(state, job_id, stage_id, note=""):
    stage = find_stage(get_job(state, job_id), stage_id)
    if stage["status"] != "blocked":
        raise SystemExit("stage is %s, not blocked" % stage["status"])
    stage["status"], stage["result"] = "pending", None
    if note:
        stage["note"] = note


def retry_stage(state, job_id, stage_id):
    stage = find_stage(get_job(state, job_id), stage_id)
    if stage["status"] != "error":
        raise SystemExit("stage is %s, not error" % stage["status"])
    stage["status"], stage["result"] = "pending", None


def append_stages(state, job_id, stage_ids):
    """Insert the new stages right after the last already-finished stage (i.e. at
    current_stage's position), not at the end of the list. Completion is strictly
    left-to-right, so that position is always the first stage that isn't done/skipped
    yet. Appending at the literal end would let a static stage still queued after the
    one that triggered this call (e.g. `hiring_manager` after `recruiter_review` in
    DEFAULT_STAGES) run before the stages being appended now."""
    job = get_job(state, job_id)
    existing = {s["id"] for s in job["stages"]}
    for stage_id in stage_ids:
        if stage_id in existing:
            raise SystemExit("stage %r already exists" % stage_id)
    stage = current_stage(job)
    insert_at = job["stages"].index(stage) if stage is not None else len(job["stages"])
    job["stages"][insert_at:insert_at] = [new_stage(s) for s in stage_ids]


def reopen_job(state, job_id):
    job = get_job(state, job_id)
    if job["status"] != "closed":
        raise SystemExit("job is %s, not closed" % job["status"])
    job["status"] = "active"
    job["meta"]["gate_overridden"] = job["closed_reason"]
    job["closed_reason"] = ""
    for stage in job["stages"]:
        if stage["status"] == "skipped":
            stage["status"] = "pending"
        if stage["result"] == "gate_fail":
            stage["result"] = "gate_overridden"


def complete_job(state, job_id, note=""):
    job = get_job(state, job_id)
    job["status"] = "done"
    job["meta"]["completed_note"] = note


def recover_running(state):
    """After a crashed or closed session, running stages have no live agent: make them pending again."""
    count = 0
    for job in state["jobs"].values():
        for stage in job["stages"]:
            if stage["status"] == "running":
                stage["status"] = "pending"
                count += 1
    return count


def skip_rest(state, job_id):
    """Skip every pending or blocked stage so the orchestrator can append a different tail (e.g. finalize)."""
    job = get_job(state, job_id)
    count = 0
    for stage in job["stages"]:
        if stage["status"] in ("pending", "blocked"):
            stage["status"], stage["note"] = "skipped", "skipped by user decision"
            count += 1
    return count


HANDOFF_HEADER = """---
url: {url}
company: {company}
position: {position}
fingerprint: {fingerprint}
processed: {processed}
outcome: {outcome}
---
# Handoff: {title}

- **Posting:** {url}
- **Status:** {status}

## Application summary

_Filled in when the application package is finalized._

## Execution log
"""


def log_entry(path, heading, body, status="", outcome=""):
    """Append one timestamped entry to a handoff file. --status rewrites the Status line at the top.
    The orchestrator is the only writer.

    Only `posting-folder` creates handoff files. A missing file means a wrong path, and creating
    it here would send the entry to a stray file and leave it out of the posting's real handoff."""
    if not os.path.isfile(path):
        raise SystemExit("handoff file not found: %s\nPass the handoff_file that posting-folder created "
                         "(<workspace>/tailored-resumes/<Company>/<Position>/handoff.md)." % path)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if status:
        text = re.sub(r"(?m)^- \*\*Status:\*\*.*$", "- **Status:** " + status.replace("\\", "/"), text, count=1)
    if outcome:
        text = set_frontmatter_value(text, "outcome", outcome)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    text = text.rstrip("\n") + "\n\n### %s | %s\n%s\n" % (stamp, heading, body.strip())
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


# ---- posting folders and duplicate detection -------------------------------------------------

DUP_SIMILARITY = 0.95
POSTINGS_DIR = "tailored-resumes"


def safe_name(text, default="untitled"):
    """A folder-name-safe version of text: no path separators or characters Windows rejects."""
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", text or "")
    text = re.sub(r"\s+", " ", text).strip(" .")
    return text[:80].strip(" .") or default


def normalize_text(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def fingerprint(text):
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()[:16]


def similarity(a, b):
    a, b = normalize_text(a), normalize_text(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if matcher.real_quick_ratio() < DUP_SIMILARITY or matcher.quick_ratio() < DUP_SIMILARITY:
        return 0.0
    return matcher.ratio()


def read_frontmatter(path):
    """The simple key: value block at the top of a markdown file, or {} when there is none."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except OSError:
        return {}
    if not lines or lines[0].strip() != "---":
        return {}
    data = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if ": " in line:
            key, value = line.split(": ", 1)
            data[key.strip()] = value.strip()
    return {}


def set_frontmatter_value(text, key, value):
    value = str(value).replace("\n", " ")
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---", 4)
    block = text[:end]
    if re.search(r"(?m)^%s: " % re.escape(key), block):
        block = re.sub(r"(?m)^%s: .*$" % re.escape(key), lambda m: "%s: %s" % (key, value), block, count=1)
    else:
        block = block + "\n%s: %s" % (key, value)
    return block + text[end:]


def posting_records(workspace):
    """Every posting folder <company>/<posting>/ that has a handoff.md header: under
    <workspace>/tailored-resumes/, and in the workspace root, where postings lived before 0.7.0
    (still scanned, so an unmigrated history keeps counting for duplicate detection)."""
    out = []
    for root in (os.path.join(workspace, POSTINGS_DIR), workspace):
        if not os.path.isdir(root):
            continue
        for company in sorted(os.listdir(root)):
            cdir = os.path.join(root, company)
            if company.startswith(".") or not os.path.isdir(cdir):
                continue
            for posting in sorted(os.listdir(cdir)):
                pdir = os.path.join(cdir, posting)
                record = read_frontmatter(os.path.join(pdir, "handoff.md")) if os.path.isdir(pdir) else {}
                if record.get("url") and record.get("processed"):
                    out.append((pdir, record))
    return out


def age_days(record, today):
    try:
        return (today - date.fromisoformat(record["processed"])).days
    except (KeyError, ValueError):
        return None


def check_url(workspace, url, window_days=60, today=None):
    """Same link already processed within the window? (Runs before any page is opened.)"""
    today = today or date.today()
    for pdir, record in posting_records(workspace):
        age = age_days(record, today)
        if record["url"] == url and age is not None and age <= window_days:
            return {"duplicate": True, "folder": pdir, "processed": record["processed"],
                    "outcome": record.get("outcome", ""), "reason": "same link"}
    return {"duplicate": False}


def posting_folder(workspace, company, position, url, from_dir, window_days=60, today=None):
    """Duplicate check on the description; otherwise create the posting folder and its handoff.md.

    Duplicate: a posting of this company with the same position, processed within the window, whose
    description is the same (or at least DUP_SIMILARITY alike). Otherwise the folder is <position>, or
    '<position> N' when that name is taken. The posting files are copied in from from_dir."""
    today = today or date.today()
    try:
        with open(os.path.join(from_dir, "job-description.md"), encoding="utf-8") as fh:
            description = fh.read()
    except OSError:
        description = ""  # e.g. a closed posting whose text could not be captured
    fp = fingerprint(description)
    company_dir = safe_name(company, "unknown company")
    cdir = os.path.join(workspace, POSTINGS_DIR, company_dir)
    base = safe_name(position, "untitled position")
    taken = 0
    for pdir, record in posting_records(workspace):
        if os.path.basename(os.path.dirname(pdir)) != company_dir:
            continue
        name = os.path.basename(pdir)
        m = re.fullmatch(re.escape(base) + r"(?: (\d+))?", name)
        if not m:
            continue
        taken = max(taken, int(m.group(1) or 1))
        age = age_days(record, today)
        if age is None or age > window_days:
            continue
        same = bool(description.strip()) and record.get("fingerprint") == fp
        if not same and description.strip():
            try:
                with open(os.path.join(pdir, "job-description.md"), encoding="utf-8") as fh:
                    same = similarity(fh.read(), description) >= DUP_SIMILARITY
            except OSError:
                same = False
        if same:
            return {"duplicate": True, "folder": pdir, "processed": record["processed"],
                    "outcome": record.get("outcome", ""), "reason": "same position and description"}
    # also count folders without a record, so a name is never reused
    for existing in (cdir, os.path.join(workspace, company_dir)):
        if os.path.isdir(existing):
            for name in os.listdir(existing):
                m = re.fullmatch(re.escape(base) + r"(?: (\d+))?", name)
                if m:
                    taken = max(taken, int(m.group(1) or 1))
    name = base if taken == 0 else "%s %d" % (base, taken + 1)
    pdir = os.path.join(cdir, name)
    os.makedirs(pdir)
    # The screening summary is here when intake ran the job screen too: the folder did not exist yet.
    for fname in ("posting.md", "job-description.md", "job-screening-summary.md"):
        src = os.path.join(from_dir, fname)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(pdir, fname))
    with open(os.path.join(pdir, "handoff.md"), "w", encoding="utf-8") as fh:
        fh.write(HANDOFF_HEADER.format(title="%s at %s" % (position, company), url=url, status="in progress",
                                       company=company, position=position, fingerprint=fp,
                                       processed=today.isoformat(), outcome="in-progress"))
    return {"duplicate": False, "dir": pdir, "handoff_file": os.path.join(pdir, "handoff.md"), "name": name}


TRACKER_COLUMNS = ["date", "company", "position", "url", "outcome", "reason", "persona", "hm_title",
                   "hm_confidence", "rounds", "verdict", "folder", "flags"]


def track_row(path, url, values):
    """Upsert a tracker row keyed by url. Unknown keys are rejected so the CSV stays tidy."""
    for key in values:
        if key not in TRACKER_COLUMNS:
            raise SystemExit("unknown tracker column %r; allowed: %s" % (key, ", ".join(TRACKER_COLUMNS)))
    rows = []
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    for row in rows:
        if row.get("url") == url:
            row.update(values)
            break
    else:
        rows.append({"date": datetime.now().strftime("%Y-%m-%d"), "url": url, **values})
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=TRACKER_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in TRACKER_COLUMNS})


def summarize(state):
    rows = []
    for job_id, job in state["jobs"].items():
        stage = current_stage(job)
        rows.append({
            "job": job_id,
            "status": job["status"],
            "at": "-" if stage is None else "%s:%s" % (stage["id"], stage["status"]),
            "closed_reason": job["closed_reason"],
            "meta": job["meta"],
        })
    running = sum(lane_usage(state).values())
    # idle    = active job whose planned stages are all done: the orchestrator must append
    #           more stages (e.g. the tailoring loop) or call `complete`.
    # blocked = stage waiting for user input;  errors = stage that failed and needs retry/decision.
    idle, blocked, errors = [], [], []
    for job_id, job in state["jobs"].items():
        if job["status"] != "active":
            continue
        stage = current_stage(job)
        if stage is None:
            idle.append(job_id)
        elif stage["status"] == "blocked":
            blocked.append({"job": job_id, "stage": stage["id"], "note": stage["note"]})
        elif stage["status"] == "error":
            errors.append({"job": job_id, "stage": stage["id"], "note": stage["note"]})
    finished = all(r["status"] != "active" for r in rows)
    return {"jobs": rows, "running": running, "idle": idle, "blocked": blocked, "errors": errors,
            "all_finished": finished and running == 0}


# ---- advance: record agent results and claim the next work in one call -----------------------

SETTING_DEFAULTS = {"max_rounds": 3, "window": 60, "tracker": "tailored-resumes/tracker.csv",
                    "open_questions": "experience-collection/open-interview-questions.md", "on_wall": "ask_user"}
WALL_ERRORS = ("login_wall", "captcha", "verification")
STAGE_LABELS = {"intake": "Intake", "company": "Company screen", "job_screen": "Job screen",
                "recruiter_review": "Recruiter review", "recruiter_tailor": "CV tailoring",
                "hiring_manager": "Hiring manager", "profile": "JD profile", "review": "CV review",
                "tailor": "CV tailoring", "finalize": "Finalize"}
SUMMARY_FILES = {"intake": "posting.md", "company": "company-screening-summary.md",
                 "job_screen": "job-screening-summary.md", "recruiter_review": "cv-review-summary.md",
                 "recruiter_tailor": "cv-tailoring-history.md", "hiring_manager": "hiring-manager-summary.md",
                 "profile": "jd-profiler-summary.md", "review": "cv-review-summary.md",
                 "tailor": "cv-tailoring-history.md", "finalize": "handoff.md"}
# Agents echo a generic stage name; the ledger id may carry a phase prefix and a round number.
STAGE_ALIASES = {"review": {"review", "recruiter_review"}, "recruiter_review": {"review", "recruiter_review"},
                 "tailor": {"tailor", "recruiter_tailor"}, "recruiter_tailor": {"tailor", "recruiter_tailor"}}


def parse_results(text):
    """Every RESULT block in text, as dicts: the `key: value` fields, `extra` as a dict, and
    the numbered `questions` as a list of dicts. Anything around the blocks is ignored."""
    results, current, section = [], None, None
    for raw in text.splitlines():
        line = raw.strip()
        if line == "RESULT":
            current, section = {"extra": {}, "questions": []}, None
            results.append(current)
            continue
        if current is None or not line or line.startswith("```"):
            continue
        item = re.match(r"\d+[.)]\s+(.*)", line)
        if item:
            if section == "questions":
                parts = re.split(r"\s*\|\s*(?=(?:concern|evidence_needed|verdict|searched|checked)=)", item.group(1))
                question = {"question": parts[0]}
                for part in parts[1:]:
                    key, _, value = part.partition("=")
                    question[key] = value.strip()
                current["questions"].append(question)
            continue
        field = re.match(r"(job_id|stage|status|gate|summary|artifact|extra|concerns|questions):\s*(.*)", line)
        if not field:
            continue
        key, value = field.group(1), field.group(2).strip()
        section = key
        if key == "extra":
            for pair in re.split(r";\s*(?=[a-z_]+=)", value):
                name, eq, val = pair.partition("=")
                if eq:
                    current["extra"][name.strip()] = val.strip()
        elif key == "stage":
            current["stage"] = value.split("#")[0].split()[0] if value else ""
        elif key not in ("concerns", "questions"):
            current[key] = value
    return results


def round_of(job, stage_id):
    if "#" in stage_id:
        return int(stage_id.split("#")[1])
    if stage_id == "review":
        return int(job["meta"].get("rounds") or 0) + 1
    return 1


def queue_questions(path, job_id, job, questions, today=None):
    today = today or date.today()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    else:
        template = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "setup",
                                "references", "workspace-template", "open-interview-questions.md")
        with open(template, encoding="utf-8") as fh:
            text = fh.read()
    text = re.sub(r"(?m)^\(none yet\)\n?", "", text).rstrip("\n")
    number = max([int(n) for n in re.findall(r"(?m)^### OQ-(\d+)", text)], default=0)
    for question in questions:
        number += 1
        text += ("\n\n### OQ-%03d · queued %s\n- source: job-%s (%s · %s)\n- question: %s\n- evidence_needed: %s"
                 % (number, today.isoformat(), job_id.replace("job-", "", 1), job["meta"].get("company", "unknown"),
                    job["meta"].get("position", "unknown"), question["question"],
                    question.get("evidence_needed", "not specified")))
        # Proof that the collection was searched first; absent from questions in the older format.
        for field in ("verdict", "searched", "checked"):
            if question.get(field):
                text += "\n- %s: %s" % (field, question[field])
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")


def advance_one(state, state_path, result, settings, hold=()):
    """Apply one RESULT. Returns (line describing what was recorded, attention item or None)."""
    job_id = result.get("job_id", "")
    job = get_job(state, job_id)
    reported = result.get("stage", "")
    accepted = STAGE_ALIASES.get(reported, {reported})
    stage = next((s for s in job["stages"]
                  if s["status"] == "running" and s["lane"] != "human" and s["id"].split("#")[0] in accepted), None)
    if stage is None and reported == "job_screen" and result.get("status") == "done" and job["status"] == "active":
        # The second block from an intake agent that ran the screen: nobody claimed this stage.
        upcoming = current_stage(job)
        if upcoming is not None and upcoming["id"] == "job_screen" and upcoming["status"] == "pending":
            stage = upcoming
            stage["status"], stage["started"] = "running", now()
    if stage is None:
        return "%s %s: no running stage matches, nothing recorded (already recorded?)" % (job_id, reported), None
    stage_id = stage["id"]
    base = stage_id.split("#")[0]
    status, gate = result.get("status", ""), result.get("gate", "n/a")
    summary, extra, meta = result.get("summary", ""), result["extra"], job["meta"]
    workspace = settings["workspace"]

    def attention(kind, **more):
        return {"job": job_id, "stage": stage_id, "kind": kind, "summary": summary, **more}

    def log(body, heading=None, status_line="", outcome=""):
        path = meta.get("handoff_file")
        if path:
            log_entry(path, heading or STAGE_LABELS.get(base, base), body, status=status_line, outcome=outcome)

    def track(outcome, reason="", **more):
        values = {"outcome": outcome, "reason": reason, "company": meta.get("company", ""),
                  "position": meta.get("position", ""), "persona": meta.get("persona_id", ""),
                  "hm_title": meta.get("hm_title", ""), "hm_confidence": meta.get("hm_confidence", ""),
                  "rounds": meta.get("rounds", ""), "folder": meta.get("posting_dir", ""),
                  "flags": meta.get("flags", ""), **more}
        track_row(os.path.join(workspace, settings["tracker"]), job["url"], values)

    def close():
        finish_stage(state, job_id, stage_id, "gate_fail", summary)
        outcome = "skipped:" + base
        log("fail · %s · see %s" % (summary, SUMMARY_FILES.get(base, "")),
            status_line="skipped: " + base, outcome=outcome)
        track(outcome, summary)
        return "%s %s: gate_fail, job closed (%s)" % (job_id, stage_id, summary), None

    if status == "needs_input":
        finish_stage(state, job_id, stage_id, "needs_input", summary)
        log("needs input · " + summary)
        return "%s %s: blocked on the user" % (job_id, stage_id), attention("needs_input")

    if status == "error":
        finish_stage(state, job_id, stage_id, "error", summary)
        log("error · " + summary)
        if summary.strip().lower().startswith(WALL_ERRORS):
            if settings["on_wall"] == "skip_job":
                return close()
            return "%s %s: error (%s)" % (job_id, stage_id, summary), attention("browser_wall")
        if not stage.get("retried") and "browser tools unavailable" not in summary.lower():
            stage["retried"] = True
            retry_stage(state, job_id, stage_id)
            return "%s %s: error (%s), retrying once" % (job_id, stage_id, summary), None
        return "%s %s: error (%s)" % (job_id, stage_id, summary), attention("error")

    if status != "done":
        raise SystemExit("%s %s: unknown status %r in RESULT" % (job_id, reported, status))

    if base == "intake":
        company, position = extra.get("company"), extra.get("position")
        if not company or not position:
            raise SystemExit("%s intake: RESULT extra needs company=...; position=..." % job_id)
        job_dir = os.path.join(os.path.dirname(os.path.abspath(state_path)), job_id)
        folder = posting_folder(workspace, company, position, job["url"], job_dir, int(settings["window"]))
        if folder["duplicate"]:
            note = "duplicate of %s (%s, %s)" % (folder["folder"], folder["processed"], folder["outcome"])
            finish_stage(state, job_id, stage_id, "gate_fail", note)
            return "%s intake: %s, job closed" % (job_id, note), None
        meta.update(company=company, position=position, posting_dir=folder["dir"], handoff_file=folder["handoff_file"])
        if gate == "fail":
            return close()

    elif base == "company":
        if extra.get("flags"):
            meta["flags"] = "; ".join(x for x in (meta.get("flags"), extra["flags"]) if x)
        if gate != "pass":
            if extra.get("blocklisted") == "true":
                return close()
            if gate not in ("fail", "flag"):
                raise SystemExit("%s company: gate must be pass, fail or flag, got %r" % (job_id, gate))
            finish_stage(state, job_id, stage_id, "needs_input", summary)
            log("%s · see company-screening-summary.md" % gate, status_line="waiting for your decision on the company")
            return "%s company: %s, waiting for the user" % (job_id, gate), attention("company_decision")

    elif gate == "fail":
        return close()

    if base == "job_screen" and extra.get("flags"):
        meta["flags"] = "; ".join(x for x in (meta.get("flags"), extra["flags"]) if x)

    if base == "hiring_manager":
        for source, key in (("persona_id", "persona_id"), ("persona_file", "persona_file"), ("hm_title", "hm_title"),
                            ("confidence", "hm_confidence"), ("persona_gap", "persona_gap")):
            if extra.get(source):
                meta[key] = extra[source]

    if base in ("review", "recruiter_review"):
        verdict = extra.get("verdict", "").upper()
        if verdict not in ("INTERVIEW", "PASS"):
            raise SystemExit("%s %s: RESULT extra needs verdict=INTERVIEW or verdict=PASS" % (job_id, stage_id))
        number = round_of(job, stage_id)
        meta["rounds"] = str(number)
        if base == "review":
            meta["hm_verdict"] = verdict
        line = "round %d %s" % (number, verdict)
        if verdict == "PASS" and (number >= int(settings["max_rounds"]) or job_id in hold):
            finish_stage(state, job_id, stage_id, "needs_input", summary)
            log("%s · see cv-review-summary.md" % line, status_line="CV %s, waiting for your decision" % line)
            return "%s %s: %s, waiting for the user" % (job_id, stage_id, line), attention("review_decision", round=number)
        finish_stage(state, job_id, stage_id, "done")
        prefix = "recruiter_" if base == "recruiter_review" else ""
        if verdict == "PASS":
            append_stages(state, job_id, ["%s%s#%d" % (prefix, kind, number + 1) for kind in ("tailor", "approval", "review")])
        elif base == "review":
            append_stages(state, job_id, ["finalize"])
        log("%s · see cv-review-summary.md" % line, status_line="CV " + line)
        return "%s %s: %s" % (job_id, stage_id, line), None

    finish_stage(state, job_id, stage_id, "done")

    if base == "finalize":
        complete_job(state, job_id)
        ready = meta.get("hm_verdict") == "INTERVIEW"
        outcome = "ready" if ready else "ready-override"
        log(summary, status_line="ready: INTERVIEW" if ready else "ready: applying despite PASS", outcome=outcome)
        track(outcome, verdict="INTERVIEW" if ready else "PASS")
        return "%s finalize: %s" % (job_id, outcome), attention("ready", posting_dir=meta.get("posting_dir", ""))

    body = "%s · %s · see %s" % (gate if gate != "n/a" else "done", summary, SUMMARY_FILES.get(base, ""))
    if base in ("tailor", "recruiter_tailor") and result["questions"]:
        queue_questions(os.path.join(workspace, settings["open_questions"]), job_id, job, result["questions"])
        body += " · %d question(s) queued" % len(result["questions"])
    log(body, status_line="company screen passed" if base == "company" else "")
    return "%s %s: done" % (job_id, stage_id), None


def advance(state, state_path, text, settings, hold=()):
    results = parse_results(text)
    if not results:
        raise SystemExit("no RESULT block on stdin")
    recorded, attention = [], []
    for result in results:
        line, item = advance_one(state, state_path, result, settings, hold)
        recorded.append(line)
        if item:
            attention.append(item)
        # Saved per result: advance_one also writes handoff and tracker files, so a later
        # block that fails must not roll back the ledger for the ones already applied.
        save(state_path, state)
    start = claim_next(state)
    save(state_path, state)
    for task in start:
        task["meta"] = {k: v for k, v in task["meta"].items() if k not in ("handoff_file", "flags")}
    summary = summarize(state)
    # Human-lane stages are claimed like any other but no agent runs them: report them apart,
    # or "running > 0" would tell the orchestrator to wait for a notification that never comes.
    approvals = [{"job": job_id, "stage": s["id"]} for job_id, job in state["jobs"].items()
                 for s in job["stages"] if s["status"] == "running" and s["lane"] == "human"]
    out = {"recorded": recorded, "start": start, "agents_running": summary["running"] - len(approvals)}
    if approvals:
        out["approvals"] = approvals
    if attention:
        out["attention"] = attention
    for key in ("idle", "blocked", "errors"):
        if summary[key]:
            out[key] = summary[key]
    if summary["all_finished"]:
        out["all_finished"] = True
    return out


def add_setting_flags(parser):
    parser.add_argument("--workspace")
    parser.add_argument("--max-rounds", type=int)
    parser.add_argument("--window", type=int)
    parser.add_argument("--tracker")
    parser.add_argument("--open-questions")
    parser.add_argument("--on-wall", choices=["ask_user", "skip_job"])


def merge_settings(state, args):
    stored = state.setdefault("settings", {})
    for key in ["workspace", *SETTING_DEFAULTS]:
        value = getattr(args, key, None)
        if value is not None:
            stored[key] = os.path.abspath(value) if key == "workspace" else value
    return {**SETTING_DEFAULTS, **stored}


def parse_lanes(text):
    lanes = {}
    for part in text.split(","):
        name, _, value = part.partition("=")
        lanes[name.strip()] = int(value)
    return lanes


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    def command(name, job=False, stage=False, extra=()):
        p = sub.add_parser(name)
        p.add_argument("--state", required=True)
        if job:
            p.add_argument("--job", required=True)
        if stage:
            p.add_argument("--stage", required=True)
        for flag, kwargs in extra:
            p.add_argument(flag, **kwargs)
        return p

    add_setting_flags(command("init", extra=[("--urls", {"nargs": "+", "required": True}), ("--lanes", {}),
                                             ("--stages", {}), ("--force", {"action": "store_true"})]))
    add_setting_flags(command("advance", extra=[("--hold", {"nargs": "+", "default": []})]))
    command("next")
    command("finish", True, True, [("--result", {"required": True, "choices": ["done", "gate_fail", "needs_input", "error"]}),
                                   ("--note", {"default": ""})])
    command("resolve", True, True, [("--note", {"default": ""})])
    command("retry", True, True)
    command("append", True, extra=[("--stages", {"required": True})])
    command("set", True, extra=[("--key", {"required": True}), ("--value", {"required": True})])
    command("reopen", True)
    command("complete", True, extra=[("--note", {"default": ""})])
    command("recover")
    command("skip-rest", True)
    p = sub.add_parser("log")
    p.add_argument("--file", required=True)
    p.add_argument("--heading", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--status", default="")
    p.add_argument("--outcome", default="")
    p = sub.add_parser("check-url")
    p.add_argument("--workspace", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--window", type=int, default=60)
    p = sub.add_parser("posting-folder")
    for flag in ("--workspace", "--company", "--position", "--url", "--from-dir"):
        p.add_argument(flag, required=True)
    p.add_argument("--window", type=int, default=60)
    command("status", extra=[("--json", {"action": "store_true"})])
    p = sub.add_parser("track")
    p.add_argument("--file", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--set", nargs="+", default=[], metavar="key=value")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.cmd == "init":
        if os.path.exists(args.state) and not args.force:
            raise SystemExit("state file exists; pass --force to overwrite")
        os.makedirs(os.path.dirname(os.path.abspath(args.state)), exist_ok=True)
        state = init_state(args.urls, parse_lanes(args.lanes) if args.lanes else None,
                           args.stages.split(",") if args.stages else None)
        merge_settings(state, args)
        save(args.state, state)
        print(json.dumps({"jobs": list(state["jobs"])}))
        return

    if args.cmd == "log":
        log_entry(args.file, args.heading, args.body, args.status, args.outcome)
        return

    if args.cmd == "check-url":
        print(json.dumps(check_url(args.workspace, args.url, args.window)))
        return

    if args.cmd == "posting-folder":
        print(json.dumps(posting_folder(args.workspace, args.company, args.position, args.url, args.from_dir, args.window)))
        return

    if args.cmd == "track":
        values = dict(item.split("=", 1) for item in args.set)
        track_row(args.file, args.url, values)
        return

    state = load(args.state)
    if args.cmd == "advance":
        settings = merge_settings(state, args)
        if not settings.get("workspace"):
            raise SystemExit("this run has no workspace setting; pass --workspace <workspace> once")
        print(json.dumps(advance(state, args.state, sys.stdin.read(), settings, args.hold), indent=1))
    elif args.cmd == "skip-rest":
        print(json.dumps({"skipped": skip_rest(state, args.job)}))
        save(args.state, state)
    elif args.cmd == "recover":
        print(json.dumps({"reset": recover_running(state)}))
        save(args.state, state)
    elif args.cmd == "next":
        picked = claim_next(state)
        save(args.state, state)
        print(json.dumps({"start": picked, **summarize(state)}, indent=2))
    elif args.cmd == "finish":
        finish_stage(state, args.job, args.stage, args.result, args.note)
        save(args.state, state)
    elif args.cmd == "resolve":
        resolve_stage(state, args.job, args.stage, args.note)
        save(args.state, state)
    elif args.cmd == "retry":
        retry_stage(state, args.job, args.stage)
        save(args.state, state)
    elif args.cmd == "append":
        append_stages(state, args.job, args.stages.split(","))
        save(args.state, state)
    elif args.cmd == "set":
        get_job(state, args.job)["meta"][args.key] = args.value
        save(args.state, state)
    elif args.cmd == "reopen":
        reopen_job(state, args.job)
        save(args.state, state)
    elif args.cmd == "complete":
        complete_job(state, args.job, args.note)
        save(args.state, state)
    elif args.cmd == "status":
        summary = summarize(state)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            for row in summary["jobs"]:
                reason = " | %s" % row["closed_reason"] if row["closed_reason"] else ""
                print("%-8s %-7s %-22s%s" % (row["job"], row["status"], row["at"], reason))
            print("running=%d all_finished=%s" % (summary["running"], summary["all_finished"]))


if __name__ == "__main__":
    main()

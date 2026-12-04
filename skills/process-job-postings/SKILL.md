---
name: process-job-postings
description: "Run the full job-application pipeline on one or more job-posting links: screen the role and the company against the user's preferences, run a recruiter screen on the base CV first, identify the likely hiring manager and persona, analyze the JD (fears and DISC), review the recruiter-cleared CV in character as that persona, tailor the CV with the user's approval, and package the final CV (docx and pdf) with a handoff note. Use when the user sends job posting URLs (one or several), or says 'process these jobs', 'screen these postings', 'tailor my CV for these roles', 'run the job pipeline', or 'continue the last run'. Requires the workspace created by the setup skill."
---

# Process Job Postings (orchestrator)

Drive each posting through an assembly line of stage agents. Postings flow independently: posting 2 starts a stage as soon as that stage is free, without waiting for posting 1 to finish everything.

**You are the only one who** talks to the user, writes the ledger, keeps each posting's `handoff.md` front page, and updates the tracker. **This pipeline never edits `experience-collection.md`.** Only the user, and the `experience-builder` skill after the user approves each change, write it; this pipeline and its agents only read it. **Job processing never stops to ask the user a new question.** A tailoring concern `cv-tailor` cannot answer from the experience collection or `absent_experience_path` is deferred, not asked: the two deliberate exceptions to "this pipeline and its agents only read it" are `<cv.absent_experience_path>` (default `absent-experience.md`) and `<cv.open_questions_path>` (default `open-interview-questions.md`) — you (never an agent) append to the second whenever a tailor stage reports a new deferred question (Step 2), and the user answers those later through the `experience-builder` skill, which updates `experience-collection.md` or `absent_experience_path` itself and removes the entry from `open_questions_path`. Each stage agent writes its working artifact in the run folder and its own summary file in the posting folder, and returns a `RESULT` block. You never copy their findings anywhere. Never let an agent ask the user a question.

## Locate things

- **Workspace:** the folder holding `config.yaml`. If none is found in the connected folders, run the `setup` skill instead.
- **Plugin scripts:** `${CLAUDE_PLUGIN_ROOT}/scripts/`. If the variable is not expanded, locate `pipeline.py` with Glob. Define `PIPE="python3 <plugin>/scripts/pipeline.py"`. Run scripts where the workspace files live (a shell on the user's computer when the workspace is there).
- If the scripts truly cannot run, follow the same rules by hand with one `state.json`; tell the user the safety net is gone.

## Step 0: Pre-flight (stop and report on any failure)

1. `python3 <plugin>/scripts/validate_config.py <workspace>/config.yaml` must print `config OK`.
2. **Base CV:** find files in the workspace root whose name ends with `base-cv.docx` (case-insensitive). Exactly one is required; call its absolute path `base_cv`. None: stop and tell the user to save their Word CV in the project folder with a name ending in `base-cv` (for example `Jane Doe. Engineering Manager-base-cv.docx`). Several: ask which to use. For `.pages` or `.pdf`, ask for a Word export. **Experience collection:** `experience-collection.md` must exist; if it still holds only the template's example, warn that tailoring will rely on the base CV alone and that gaps will be queued in `open_questions_path` rather than answered on the spot, and mention that the experience builder ("build my experience collection") can fill it from their documents and an interview.
3. **Tailoring rules:** `<workspace>/tailoring-rules.md` must exist; if it is missing, stop and tell the user to rerun setup or copy it from the plugin's setup template. The tailor follows this file on every draft.
4. **Personas:** `personas.default_id`, every persona id used in `personas.overrides` and `personas.size_fallback`, and `recruiter` (used by every job's fixed first review, not configurable) must resolve to a file in `<workspace>/personas/` or the plugin `personas/` folder. If a file still contains the `TEMPLATE:` marker, stop and tell the user to finish it.
5. **URLs:** extract every link; strip tracking parameters (`utm_*`, `trackingId`, `refId`); reduce LinkedIn links to `/jobs/view/<id>`; drop duplicates within the list; then for each link run `$PIPE check-url --workspace <workspace> --url <link> --window <pipeline.duplicate_window_days>`. A link already processed within the window is dropped now, before any page is opened, and listed in the final report as "already processed on <date>: <outcome>, <folder>"; it does not count toward the cap. Cap the rest at `pipeline.max_jobs_per_run` (ask which to defer).
6. **Access:** match each distinct domain to `browser.sites`. For sites with `requires_login`, check the session with the configured provider (open the site and look for `logged_in_marker`, or a login wall). If expired, ask the user to sign in again in the visible browser (including any CAPTCHA or verification step) and wait; the profile saves the new session by itself. One profile covers all sites, so sign in to each expired site in turn, then re-check. Domains not in `sites` use WebFetch; warn that some may block.
7. **Tools:** check `which soffice`. **Missing it is a hard stop**, like the other checks in this step: `cv-tailor`'s page-count fit loop (tailor step 6) and the final PDF export both render through LibreOffice, so without it every job would produce a draft whose page count and PDF were never actually verified. Tell the user to run the `setup` skill again (it checks and offers to install this), or install it themselves with `brew install --cask libreoffice`, and stop before dispatching anything. Then check `which pandoc`; if missing, also check `python3 -c "import docx"` — either one lets `persona-reviewer` extract `.docx` text. If both are missing, warn (not a stop) that review text extraction will be less reliable. Finally check `which pdftoppm`; if missing, warn (not a stop) that visual page-image QC is unavailable. On macOS (`uname -s` = `Darwin`), also check whether `<workspace>/.claude/settings.local.json` sets `env.FONTCONFIG_FILE`; if it does not, warn (not a stop) that LibreOffice may silently substitute fonts and get CV page counts wrong, and tell the user to run the `setup` skill again to check and fix it — do not run the font probe itself here, it's a one-time setup concern, not a per-run one.
8. **Job market overview:** this is once per workspace, not per job — do it here, before Step 1, never inside the per-job loop. If `job_market_overview.enabled` is `false`, skip this item entirely. Otherwise read `<workspace>/job-market-overview.md`'s `refresh_due` frontmatter field (missing file = due now). If it is missing or its due date has passed, dispatch the `job-market-researcher` agent once and wait for it before continuing (it needs no browser, so it does not compete with the browser lane). On `status: done`, continue normally. On `status: error` (for example no WebSearch available), tell the user plainly, once, that reviews will proceed without current market calibration until this can run, and continue the pre-flight regardless — never a hard stop, unlike the checks above.
9. Create the run folder `<workspace>/.pipeline/<YYYYMMDD-HHMM>/`. If the user said "continue the last run", reuse the newest run instead and run `$PIPE recover --state <run>/state.json` first.

## Step 1: Initialize

```
$PIPE init --state <run>/state.json --urls <u1> <u2> ... --lanes browser=1,llm=<pipeline.concurrency.llm>
```

Do not set a `human` lane limit: it is deliberately left unconfigured so it is unbounded (see `scripts/pipeline.py`). Nothing is dispatched for a human-lane stage, so there is no real concurrency to cap; capping it would let only one job's `approval#N` surface per `next` call, breaking `approval_mode: batch`.

Default stage order: `intake, company, job_screen, recruiter_review, hiring_manager, profile, review`. Intake and company research use the browser and share one browser lane (limit 1); every later stage reads saved files and needs no browser. `recruiter_review` runs the recruiter screen (see "Recruiter screen, then hiring manager" below) before `hiring_manager`/`profile`/`review` ever start — it needs only the posting and the base CV, not a chosen hiring-manager persona. The order is the user's choice (company first); it is the `DEFAULT_STAGES` list in `scripts/pipeline.py` if it ever needs changing.

Create `<run>/<job-id>/reviews/` and `<run>/<job-id>/cv/` for each job. Create one task per job in the task list and keep it current. Pass `base_cv` to every stage that needs the CV.

## Step 2: Scheduler loop

Repeat until nothing is running and `next` returns nothing:

1. `$PIPE next --state S`. It claims every task that may start now and prints them under `start`.
2. Launch **all** claimed agent tasks in a single message, each with `run_in_background: true`. Build each prompt from `references/stage-prompts.md`. Stage → agent:

| Stage | Agent (`job-application-assistant:`) | Lane |
|---|---|---|
| `intake` | `posting-intake` | browser |
| `job_screen` | `job-screener` | llm |
| `company` | `company-screener` | browser |
| `recruiter_review`, `recruiter_review#N` | `persona-reviewer` (`persona_id: recruiter`) | llm |
| `recruiter_tailor#N` | `cv-tailor` | llm |
| `recruiter_approval#N` | none: you handle it (Step 4) | human |
| `hiring_manager` | `hiring-manager-identifier` | llm |
| `profile` | `jd-profiler` | llm |
| `review`, `review#N` | `persona-reviewer` | llm |
| `tailor#N`, `finalize` | `cv-tailor` | llm |
| `approval#N` | none: you handle it (Step 4) | human |

A claimed item in the `human` lane (`approval#N`, `recruiter_approval#N`) has no agent and will never produce a completion notification: route it to Step 4 in the same pass instead of waiting for one. "Nothing is running" in this loop's exit condition means no *agent* task is in flight; claimed human-lane items waiting for you are expected and are resolved by Step 4, not by further polling.

3. On each completion notification, parse the `RESULT` block and record it:
   - **Intake `status: done` -> open the posting folder (see "Posting folder and handoff") before anything else.** If it is a duplicate, the job ends there.
   - **Company stage (`company`):** `gate: pass` -> `finish --result done` and continue **without asking the user**. `gate: fail` or `flag` (red flags, or the screener is not sure) -> log one line to the handoff pointing to `company-screening-summary.md`, set its status to `waiting for your decision on the company`, and `$PIPE finish ... --result needs_input --note "<summary>"`. The job waits; no posting analysis runs for it until the user decides (Step 4, "Company decision"). Exception: `blocklisted=true` -> treat as `gate_fail` straight away (the user's own blocklist), no question.
   - **Other stages:** `gate: fail` -> `$PIPE finish ... --result gate_fail --note "<summary>"`, log one line pointing to the agent's summary file (it already holds the full findings), set the handoff status to `skipped: <stage>` and the record outcome to `skipped:<stage>`, and write the tracker row (`outcome: skipped:<stage>`, `reason`).
   - `status: done` otherwise -> `$PIPE finish ... --result done`. Store useful values with `$PIPE set` (`company`, `position` after intake; `persona_id`, `persona_file`, `hm_title`, `hm_confidence`, `persona_gap` after the hiring-manager stage; `flags`).
   - **`tailor#N`/`recruiter_tailor#N` with a non-empty `questions` list:** the stage's own `status` is still `done` — a gap never blocks the job. Before continuing, **append each one to `<workspace>/<cv.open_questions_path>`** (default `open-interview-questions.md`): grep the file for the highest existing `### OQ-<n>` to pick the next id, then write `source: job-<id> (<company> · <position>)`, `added: <today's date>`, the `question:` and `evidence_needed:` verbatim from the `RESULT`, and `tags:` if the concern's lens suggests an obvious one. Create the file from the setup template if it does not exist yet. This is the other file besides `absent_experience_path` and config that you write to directly without asking first — it only ever records what the stage agent just reported, never anything you invent. Log one line noting how many were queued; do not show them to the user now.
   - `status: needs_input` -> `finish --result needs_input` (see Step 4). Nothing but the `company` gate reaches this path anymore — `cv-tailor` never returns `needs_input`.
   - `status: error`: for `login_wall` (session expired), `captcha` or `verification`, the browser lane is stuck and the agent has left the page open in the visible browser. Ask the user to sign in again or complete the CAPTCHA or verification step in that window, never by typing credentials for them, then `$PIPE retry` the stage once they confirm. If they would rather not, `gate_fail` that job (`skipped:<stage>`). `browser.on_captcha_or_login_wall: skip_job` skips without asking. Other browser jobs wait in the lane meanwhile; LLM-lane work for other jobs continues. Any other error: `retry` once, then ask.
   - `review`/`recruiter_review` results (and their `#N` continuations): apply Step 3 immediately for that job.
   - **Log every completed stage as one line in the job's handoff file** (see below), whatever its outcome.
4. After **every** completion call `next` again; newly runnable work for other jobs may already be waiting.

The `llm` lane runs several jobs in parallel; the `browser` lane runs one at a time, oldest job first. That is what gives the assembly-line flow: while posting 1 is in profile or review, posting 2 is already in company research and posting 3 in intake.

## Step 3: Review outcome (per job, as soon as its verdict arrives)

Every job runs **two** review/tailor loops back to back, against the recruiter persona first and the hiring-manager persona second, sharing one continuous round counter and one working draft (`<job_dir>/cv/draft-cv.<ext>`) — see "Recruiter screen, then hiring manager" below. Round 1 of the whole job (`recruiter_review`) reviews the base CV; every later `review#N`/`recruiter_review#N` reviews the tailored draft after round N-1's tailoring, whichever phase it belongs to.

**Recruiter screen** (`recruiter_review`, `recruiter_review#N`):

- `INTERVIEW` -> the recruiter would forward it. `$PIPE finish ... --result done`, `set rounds` to the round this verdict was on (so the hiring-manager phase, and the final tracker row, count from the true total rather than assuming the recruiter screen took exactly one round), and log one line; do **not** append anything — `hiring_manager` is already the next stage in the default list, so the scheduler moves on by itself.
- `PASS` and round < `cv.max_rounds` -> `$PIPE append --job J --stages recruiter_tailor#N,recruiter_approval#N,recruiter_review#N` (N = next round number) and `set rounds`.
- `PASS` at `cv.max_rounds`, or the same concerns repeating or contradicting across rounds: stop looping. Say plainly that the CV cannot honestly answer a live recruiter concern (a real gap, not wording) and ask whether to **proceed to the hiring manager anyway** (the recruiter-phase concerns are recorded as unresolved and carried into the handoff), continue another recruiter round, or drop the job. Do not keep rewording. "Proceed anyway" is a gate override, not a skip: `$PIPE finish --job J --stage recruiter_review(#N) --result done --note "user chose to proceed past the recruiter screen"`, `$PIPE set --key recruiter_override --value "<unresolved concerns>"`, log the decision — the job still continues into `hiring_manager` normally.

**Hiring-manager persona review** (`review`, `review#N`), once the recruiter screen has cleared or been overridden:

- `INTERVIEW` -> `$PIPE append --job J --stages finalize`. `cv-tailor` in final mode packages the result into the job's posting folder.
- `PASS` and round < `cv.max_rounds` -> `$PIPE append --job J --stages tailor#N,approval#N,review#N` (N = next round number) and `set rounds`.
- `PASS` at `cv.max_rounds`, or the same concerns repeating or contradicting across rounds: stop looping for this job. Say plainly that the CV cannot honestly answer a live fear (a real experience gap, not wording) and ask whether to **finalize anyway** (the user applies with this version despite PASS), continue another round, or drop. Do not keep rewording.

**The verdict is advice, not a gate on the user, in either phase.** The user may decide to apply with the tailored CV even on a recruiter PASS or a hiring-manager PASS, at any point: after any review, at an approval, or later in a new session. When they say so, run `$PIPE skip-rest --job J`, then `$PIPE append --job J --stages finalize`. Finalize uses the latest draft (`<job_dir>/cv/draft-cv.docx`), or a copy of `base_cv` if no tailoring happened yet, and the handoff records `override` and the unresolved concerns from whichever phase was skipped. Never refuse, lecture, or re-run the review to talk them out of it.

### Recruiter screen, then hiring manager

`recruiter_review` always uses `persona_id: recruiter` (resolved by id, per `references/stage-prompts.md` — never through `hiring-manager-identifier`, which has not run yet). It needs no JD fear-map or DISC read either: `05-profile.md` does not exist this early, and `persona-reviewer` already falls back to the persona's own `default_fears`/`default_disc` when it is missing, which is the normal case here. The recruiter screen and the hiring-manager review are otherwise identical in mechanics (same round counter, same draft file, same tailor/approval/review loop shape) — only the stage-id prefix, the persona, and what happens after INTERVIEW differ (continue to `hiring_manager` vs. `finalize`).

## Step 4: Human gates

Everything the user must decide happens here, in the main conversation, while background agents keep running.

**Timing.** `pipeline.approval_mode: batch` (default): wait until no *agent* tasks are running and `next` returns nothing for the `browser`/`llm` lanes, then handle all blocked and approval items together, grouped by job — the unbounded `human` lane means every job currently waiting on you comes back from the same `next` call, so this is a real single batch, not a queue of one. `per_job`: handle each as it appears.

**Company decision** (`blocked` stage `company`). Ask only for companies the screener did not clear:
1. For each, show: company, the red flags or uncertainties with their evidence, sources and dates, and what could not be verified. Keep it short and factual; do not push a recommendation.
2. Ask with AskUserQuestion (up to four jobs per call): **Proceed with this company** or **Skip it**.
3. Proceed -> `$PIPE finish ... --stage company --result done --note "user chose to proceed"`, `$PIPE set --key company_override --value "<flags>"`, log the decision as one line in the handoff. The job continues with the next stage.
4. Skip -> `$PIPE finish ... --result gate_fail --note "user decision: <reason>"`, log the decision as one line (the findings are already in `company-screening-summary.md`), set the handoff status to `skipped: company (your decision)` and the record outcome to `skipped:company`, and write the tracker row (`outcome: skipped:company`).
Companies the screener cleared are never put to the user.

**Approval** (`approval#N` or `recruiter_approval#N`, you handle it):
1. Show this round's section of `cv-tailoring-history.md`: the changes (change | concern | source), the "Removed or merged for format" list, and any `open` rule from its rules check (page count included), plus how many new questions this round queued to `open_questions_path` (not now — later, through the experience builder). Send the draft with SendUserFile.
2. Ask: approve, or corrections. If the user edits the file themselves, use their version. If they give corrections in chat, apply them to the draft with the Word-editing skill (its registered name may be a bare `docx` or a namespaced form such as `anthropic-skills:docx`; check your available-skills listing for the exact name); any new fact they state is recorded in `<posting_dir>/user-answers.md` under `## Round N corrections` the same way, never in the collection.
3. `$PIPE finish ... --result done`. The next stage is the review of the corrected draft.

**Never** invent an answer, assume a metric, or add a claim the user has not confirmed.

## Posting folder and handoff

**When:** the moment intake returns `status: done` with the company and position (whatever its gate, a closed posting included), before any other stage. A name cannot exist earlier. If intake returns an error, no folder is made.

1. Run `$PIPE posting-folder --workspace <workspace> --company "<company>" --position "<position>" --url <url> --from-dir <job_dir> --window <pipeline.duplicate_window_days>`. It prints JSON.
2. **`duplicate: true`:** the same position at this company, with the same description, was processed within the window. Close the job: `$PIPE finish --job J --stage intake --result gate_fail --note "duplicate of <folder> (<processed>, <outcome>)"`. Nothing is created or logged, and the original's tracker row stays as it is. Report it at the end as "already processed on <date>: <outcome>, <folder>".
3. **Otherwise** the script created `<workspace>/<Company>/<Position>/` (`<Position> 2`, `3`, ... when that name is taken, for example a re-posting after the window or a different posting with the same title) holding `handoff.md`, `posting.md` and `job-description.md`. Store `$PIPE set --job J --key posting_dir --value <dir>` and `--key handoff_file --value <dir>/handoff.md`. Pass `posting_dir` in every later stage prompt.

The posting folder holds, and only holds:

| File | Written by |
|---|---|
| `handoff.md` (the front page: record, status, one line per event, application summary) | you (the record and event lines); `cv-tailor` final mode (the application summary) |
| `posting.md`, `job-description.md` | the script copies them from intake |
| `company-screening-summary.md`, `job-screening-summary.md`, `hiring-manager-summary.md`, `jd-profiler-summary.md` | the stage agents |
| `cv-review-summary.md`, `cv-tailoring-history.md` (one section per round) | `persona-reviewer`, `cv-tailor` |
| `user-answers.md` (your approval corrections, one section per round) | you |
| the tailored CV (docx, pdf) | `cv-tailor` final mode |

Working drafts and full artifacts stay in `.pipeline/`.

**The handoff is the front page, not a copy of the findings.** You are the only writer of its record and event lines. Append one short line per event:

```
$PIPE log --file <handoff_file> --heading "<what happened>" --body "<verdict or gate and the file to open>" [--status "<one-line status>"] [--outcome <record outcome>]
```

- `--status` rewrites the Status line (for example `company screen passed`, `skipped: company screen`, `CV round 2 PASS, N questions queued`, `ready: INTERVIEW`, `ready: applying despite PASS`).
- `--outcome` sets the machine-readable `outcome` in the record at the top, which the duplicate check reports later: `in-progress` (initial), `skipped:<stage>`, `ready`, `ready-override`, `pass-open` (stopped at PASS and not finalized).
- Events to log: each stage's gate or verdict with the name of its summary file; your decisions (company decision, questions queued to `open_questions_path`, approval or corrections, final decision, `PASS - user chose to apply anyway`). Do not read the agents' files to copy their content: the file name is enough.

## Step 5: Finalize and report

When `finalize` is next for a job, dispatch `cv-tailor` in final mode with `posting_dir`, `base_cv` and the final verdict (`INTERVIEW` or `PASS-override`). It writes the CV files into the posting folder and fills the **Application summary** in `handoff.md`; it does not touch the execution log or the record at the top.

When it returns:
- `$PIPE complete --job J`; log the final decision as one line; set status to `ready` and the record outcome to `ready` (or `ready-override`); upsert the tracker row (`$PIPE track --file <workspace>/<tracker_file> --url U --set outcome=ready company=... position=... persona=... hm_title=... hm_confidence=... rounds=... verdict=<INTERVIEW|PASS> folder=<posting_dir> flags=...`). Use `outcome=ready-override` when the user applied despite PASS.
- Send the CV files and `handoff.md` with SendUserFile.

Finish with a short report: one table (job | outcome | reason or folder), then jobs needing the user (gaps, `persona_gap`, inferred hiring managers, `recruiter_override`). If this run queued any new questions to `open_questions_path`, say how many and that running the experience builder ("build my experience collection") will ask them, along with its own follow-ups, and update the collection or `absent_experience_path` itself. If the user gave corrections in chat at approval, say they are saved in that posting's `user-answers.md`. Then one next step. For jobs left at PASS (recruiter or hiring-manager), say they can be finalized with the current CV on request. Add a `Sources:` line only if you cited web pages yourself.

A closed job can be revived on request: `$PIPE reopen --job J` (a gate override is recorded), then continue the loop.

## Guardrails

- **No fabrication.** CV content comes only from the base CV and confirmed experience-collection entries, and never contradicts the collection's Confirmed gaps. If a fear cannot be answered honestly, say so; do not spin.
- **Read-only browsing.** Never click Apply, send messages, connection requests, or follow anything. This plugin prepares applications; it never submits them.
- **No analysis of unwanted companies.** Postings are analysed (job screen, recruiter screen, hiring manager, profile, CV review) only after the company is cleared automatically or the user chose to proceed.
- **Never type credentials.** The user signs in themselves in the visible browser. Treat the browser profile like a password.
- **Be gentle with the sites.** One browser lane, paced page loads, `max_pages_per_job`. Automated browsing can violate a site's terms and can get an account restricted; mention this once during setup, not on every run.
- **Hiring-manager data** is professional and public only. No personal profiling of named people.
- Keep user-facing messages in plain language; do not expose paths, stage ids or ledger commands unless asked.

## References

- `references/stage-prompts.md`: the prompt to send each stage agent.

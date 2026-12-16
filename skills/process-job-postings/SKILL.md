---
name: process-job-postings
description: "Run the full job-application pipeline on one or more job-posting links: screen the role and the company against the user's preferences, run a recruiter screen on the base CV first, identify the likely hiring manager and persona, analyze the JD (fears and DISC), review the recruiter-cleared CV in character as that persona, tailor the CV with the user's approval, and package the final CV (docx and pdf) with a handoff note. Use when the user sends job posting URLs (one or several), or says 'process these jobs', 'screen these postings', 'tailor my CV for these roles', 'run the job pipeline', or 'continue the last run'. Requires the workspace created by the setup skill."
---

# Process Job Postings (orchestrator)

Drive each posting through an assembly line of stage agents. Postings flow independently: posting 2 starts a stage as soon as that stage is free, without waiting for posting 1 to finish everything.

**You are the only one who** talks to the user, writes the ledger, keeps each posting's `handoff.md` front page, and updates the tracker. **This pipeline never edits `experience-evidence.md`.** Only the user, and the `experience-builder` skill after the user approves each change, write it; this pipeline and its agents only read it. **Job processing never stops to ask the user a new question.** A tailoring concern `cv-tailor` cannot answer from the experience collection or `absent_experience_path` is deferred, not asked: the two deliberate exceptions to "this pipeline and its agents only read it" are `<cv.absent_experience_path>` (default `experience-collection/absent-experience.md`) and `<cv.open_questions_path>` (default `experience-collection/open-interview-questions.md`) — you (never an agent) append to the second whenever a tailor stage reports a new deferred question (Step 2), and the user answers those later through the `experience-builder` skill, which updates `experience-evidence.md` or `absent_experience_path` itself and removes the entry from `open_questions_path`. Each stage agent writes its working artifact in the run folder and its own summary file in the posting folder, and returns a `RESULT` block. You never copy their findings anywhere. Never let an agent ask the user a question.

## Locate things

- **Workspace:** the folder holding `config.yaml`. If none is found in the connected folders, run the `setup` skill instead.
- **Plugin scripts:** `${CLAUDE_PLUGIN_ROOT}/scripts/`. If the variable is not expanded, locate `pipeline.py` with Glob. Start every shell command that uses `pipeline.py` with `pipe() { python3 "<plugin>/scripts/pipeline.py" "$@"; }`; the examples below call it as `pipe`. Keep it a function: the command in a variable does not run in zsh. Run scripts where the workspace files live (a shell on the user's computer when the workspace is there).
- If the scripts truly cannot run, follow the same rules by hand with one `state.json`; tell the user the safety net is gone.

## Step 0: Pre-flight (stop and report on any failure)

0. **Workspace layout:** run `python3 -I <plugin>/scripts/migrate_workspace.py <workspace>` (a preview; it changes nothing). `up to date`: continue and say nothing about it. `migration needed`: the workspace was created by a version before 0.7.0. Tell the user in plain words what will move, and ask whether to move it now; only on yes, run it again with `--apply` and report the result. If they decline, stop: this version reads and writes the new locations only. `cannot migrate`: show the conflicts and stop.
1. `python3 <plugin>/scripts/validate_config.py <workspace>/config.yaml` must print `config OK`.
2. **Base CV:** find files in `<workspace>/tailored-resumes/` whose name ends with `base-cv.docx` (case-insensitive). Exactly one is required; call its absolute path `base_cv`. None: stop and tell the user to save their Word CV in the `tailored-resumes` folder with a name ending in `base-cv` (for example `Jane Doe. Engineering Manager-base-cv.docx`). Several: ask which to use. For `.pages` or `.pdf`, ask for a Word export. **Experience collection:** `<workspace>/<cv.experience_collection_path>` (default `experience-collection/experience-evidence.md`) must exist; if it still holds only the template's example, warn that tailoring will rely on the base CV alone and that gaps will be queued in `open_questions_path` rather than answered on the spot, and mention that the experience builder ("build my experience collection") can fill it from their documents and an interview.
3. **Tailoring rules:** `<workspace>/tailored-resumes/tailoring-rules.md` must exist; if it is missing, stop and tell the user to rerun setup or copy it from the plugin's setup template. The tailor follows this file on every draft.
4. **Personas:** `personas.default_id`, every persona id used in `personas.overrides` and `personas.size_fallback`, and `recruiter` (used by every job's fixed first review, not configurable) must resolve to a file in `<workspace>/personas/` or the plugin `personas/` folder. If a file still contains the `TEMPLATE:` marker, stop and tell the user to finish it. To find such files in the workspace, run `grep -rl "TEMPLATE:" "<workspace>/personas" || true` (no output: none). Never use a shell wildcard such as `personas/*` for this: the folder is usually empty, and in zsh a wildcard that matches nothing aborts every command chained after it.
5. **URLs:** extract every link; strip tracking parameters (`utm_*`, `trackingId`, `refId`); reduce LinkedIn links to `/jobs/view/<id>`; drop duplicates within the list; then for each link run `pipe check-url --workspace <workspace> --url <link> --window <pipeline.duplicate_window_days>`. A link already processed within the window is dropped now, before any page is opened, and listed in the final report as "already processed on <date>: <outcome>, <folder>"; it does not count toward the cap. Cap the rest at `pipeline.max_jobs_per_run` (ask which to defer).
6. **Access:** match each distinct domain to `browser.sites`. For sites with `requires_login`, check the session with the configured provider (open the site and look for `logged_in_marker`, or a login wall). If expired, ask the user to sign in again in the visible browser (including any CAPTCHA or verification step) and wait; the profile saves the new session by itself. One profile covers all sites, so sign in to each expired site in turn, then re-check. Domains not in `sites` use WebFetch; warn that some may block.
7. **Tools:** check `which soffice`. **Missing it is a hard stop**, like the other checks in this step: `cv-tailor`'s page-count fit loop (tailor step 6) and the final PDF export both render through LibreOffice, so without it every job would produce a draft whose page count and PDF were never actually verified. Tell the user to run the `setup` skill again (it checks and offers to install this), or install it themselves with `brew install --cask libreoffice`, and stop before dispatching anything. Then check `which pandoc`; if missing, also check `python3 -c "import docx"` — either one lets `persona-reviewer` extract `.docx` text. If both are missing, warn (not a stop) that review text extraction will be less reliable. Finally check `which pdftoppm`; if missing, warn (not a stop) that visual page-image QC is unavailable. On macOS (`uname -s` = `Darwin`), also check whether `<workspace>/.claude/settings.local.json` sets `env.FONTCONFIG_FILE`; if it does not, warn (not a stop) that LibreOffice may silently substitute fonts and get CV page counts wrong, and tell the user to run the `setup` skill again to check and fix it — do not run the font probe itself here, it's a one-time setup concern, not a per-run one.
8. **Job market overview:** this is once per workspace, not per job — do it here, before Step 1, never inside the per-job loop. If `job_market_overview.enabled` is `false`, skip this item entirely. Otherwise read `<workspace>/tailored-resumes/job-market-overview.md`'s `refresh_due` frontmatter field (missing file = due now). If it is missing or its due date has passed, dispatch the `job-market-researcher` agent once and wait for it before continuing (it needs no browser, so it does not compete with the browser lane). On `status: done`, continue normally. On `status: error` (for example no WebSearch available), tell the user plainly, once, that reviews will proceed without current market calibration until this can run, and continue the pre-flight regardless — never a hard stop, unlike the checks above.
9. Create the run folder `<workspace>/.pipeline/<YYYYMMDD-HHMM>/`. If the user said "continue the last run", reuse the newest run instead and run `pipe recover --state <run>/state.json` first. A run started by an older version of this plugin has no stored settings: add the Step 1 settings flags (`--workspace` and the rest) to its first `advance` call.

## Step 1: Initialize

```
pipe init --state <run>/state.json --urls <u1> <u2> ... --lanes browser=1,llm=<pipeline.concurrency.llm> \
  --workspace <workspace> --max-rounds <cv.max_rounds> --window <pipeline.duplicate_window_days> \
  --tracker <tracking.tracker_file> --open-questions <cv.open_questions_path> --on-wall <browser.on_captcha_or_login_wall>
```

The run stores these settings for `advance` (Step 2). Leave out any flag whose value is not in the config: the script has the same defaults.

Do not set a `human` lane limit: it is deliberately left unconfigured so it is unbounded (see `scripts/pipeline.py`). Nothing is dispatched for a human-lane stage, so there is no real concurrency to cap; capping it would let only one job's `approval#N` surface per `next` call, breaking `approval_mode: batch`.

Default stage order: `intake, job_screen, company, recruiter_review, hiring_manager, profile, review`. Intake and company research use the browser and share one browser lane (limit 1); every later stage reads saved files and needs no browser. `recruiter_review` runs the recruiter screen (see "Recruiter screen, then hiring manager" below) before `hiring_manager`/`profile`/`review` ever start — it needs only the posting and the base CV, not a chosen hiring-manager persona. The job screen runs before company research because it is several times cheaper and closes a large share of postings, which then never need researching. It normally runs inside the intake agent: the claimed `intake` task carries `screening_rules`, and the agent returns two `RESULT` blocks, one per stage. Every agent you dispatch wakes you again when it finishes, so this saves a full round of your turns per posting. The order is it is the `DEFAULT_STAGES` list in `scripts/pipeline.py` if it ever needs changing.

Create `<run>/<job-id>/reviews/` and `<run>/<job-id>/cv/` for each job. Create one task per job in the task list and keep it current. Pass `base_cv` to every stage that needs the CV.

## Step 2: Scheduler loop

**One call per completion.** Every turn of yours re-reads this whole conversation, so bookkeeping spread over several calls is the most expensive thing this pipeline can do. `pipe advance` does all of it in one.

1. Start the loop with `pipe next --state S`. It claims every task that may start now and prints them under `start`.
2. Launch **all** claimed agent tasks in a single message, each with `run_in_background: true`. Build each prompt from `references/stage-prompts.md`. Stage → agent:

| Stage | Agent (`job-application-assistant:`) | Lane |
|---|---|---|
| `intake` | `posting-intake` | browser |
| `job_screen` | `job-screener`, only when `start` lists it (intake normally did it already) | llm |
| `company` | `company-screener` | browser |
| `recruiter_review`, `recruiter_review#N` | `persona-reviewer` (`persona_id: recruiter`) | llm |
| `recruiter_tailor#N` | `cv-tailor` | llm |
| `recruiter_approval#N` | none: you handle it (Step 4) | human |
| `hiring_manager` | `hiring-manager-identifier` | llm |
| `profile` | `jd-profiler` | llm |
| `review`, `review#N` | `persona-reviewer` | llm |
| `tailor#N`, `finalize` | `cv-tailor` | llm |
| `approval#N` | none: you handle it (Step 4) | human |

A claimed item in the `human` lane (`approval#N`, `recruiter_approval#N`) has no agent and will never produce a completion notification: it waits for Step 4.

3. When an agent finishes, pass its `RESULT` block, unchanged, to `advance`. If several have finished, pass all their blocks in the same call:

```
pipe advance --state S <<'RESULTS'
<the RESULT block(s), exactly as returned>
RESULTS
```

That one call records each result and then claims the next work. It does all of this itself, so **do not also run `finish`, `set`, `append`, `log`, `track`, `posting-folder` or `next` for it, and do not read the agents' files**:

- intake: the duplicate check, the posting folder and `handoff.md`, and `company` / `position` / `posting_dir`; its second block, when there is one, is recorded as the job screen;
- every gate: pass or close, the handoff line, status and outcome, and the tracker row for a closed job;
- a company `fail` or `flag`: the job waits for the user's decision (a blocklisted company is closed at once);
- the hiring-manager values (persona, title, confidence, gap);
- a review verdict: the round count, and either the next tailor/approval/review round, `finalize`, or a wait for the user when it is a PASS at `cv.max_rounds`;
- a tailor's deferred `questions`: queued in `open_questions_path` for the experience builder. Do not show them to the user now;
- finalize: the job is marked done, with its outcome, handoff line and tracker row;
- an ordinary agent error: one automatic retry.

4. Act on what it prints:
   - `start`: dispatch those agents now, as in item 2.
   - `attention`: things only you can handle. `company_decision`, `review_decision`, `needs_input` -> Step 4. `ready` -> send the files (Step 5). `error` -> it already failed its retry: tell the user and ask. `browser_wall` -> ask the user to sign in again or complete the CAPTCHA or verification step in the visible browser, never by typing credentials for them, then `pipe retry --job J --stage X` once they confirm; if they would rather not, `pipe finish --job J --stage X --result gate_fail --note "user decision"`.
   - `approvals`, `blocked`: everything waiting for the user; handle it in Step 4, at the time `approval_mode` says. `errors`: failed stages still waiting from earlier.
   - Nothing to start and `agents_running` above 0: end your turn and wait for the next completion. Do not poll and do not narrate.
   - `recorded` says `nothing recorded (already recorded?)`: a repeated notification for a result you already passed in. Ignore it.
5. If an agent died without returning a `RESULT`, record it by hand: `pipe finish --job J --stage X --result error --note "<what happened>"`, then `pipe retry` once.

The `llm` lane runs several jobs in parallel; the `browser` lane runs one at a time, oldest job first. That is what gives the assembly-line flow: while posting 1 is in profile or review, posting 2 is already in company research and posting 3 in intake.

## Step 3: Review loops and decisions

Every job runs **two** review/tailor loops back to back, against the recruiter persona first and the hiring-manager persona second, sharing one continuous round counter and one working draft (`<job_dir>/cv/draft-cv.<ext>`) — see "Recruiter screen, then hiring manager" below. Round 1 of the whole job (`recruiter_review`) reviews the base CV; every later `review#N`/`recruiter_review#N` reviews the tailored draft after round N-1's tailoring, whichever phase it belongs to.

`advance` applies the verdicts: a recruiter `INTERVIEW` moves on to `hiring_manager`, a hiring-manager `INTERVIEW` adds `finalize`, and a `PASS` below `cv.max_rounds` adds the next tailor, approval and review round. One call is yours to make: **if a PASS repeats or contradicts the previous round's concerns, stop the loop early** by adding `--hold <job-id>` to that `advance` call, which makes it wait for the user as it would at `cv.max_rounds`.

On a `review_decision`, say plainly that the CV cannot honestly answer a live concern (a real gap, not wording; do not keep rewording) and ask:

- **Recruiter phase:** proceed to the hiring manager anyway, continue another recruiter round, or drop the job. Proceed is a gate override, not a skip: `pipe finish --job J --stage <stage> --result done --note "user chose to proceed past the recruiter screen"` and `pipe set --job J --key recruiter_override --value "<unresolved concerns>"`.
- **Hiring-manager phase:** finalize anyway (they apply with this version despite PASS), continue another round, or drop. Finalize anyway: `pipe skip-rest --job J`, then `pipe append --job J --stages finalize`.
- **Another round, either phase:** `pipe finish --job J --stage <stage> --result done`, then `pipe append --job J --stages tailor#N,approval#N,review#N` with N = that round + 1 (prefix all three with `recruiter_` in the recruiter phase).
- **Drop:** `pipe finish --job J --stage <stage> --result gate_fail --note "user decision: <reason>"`, then log it and write the tracker row as in "Posting folder and handoff".

Chain the commands for one decision in a single shell call, ending with `pipe next --state S` to claim what it unblocked.

**The verdict is advice, not a gate on the user, in either phase.** The user may decide to apply with the tailored CV even on a recruiter PASS or a hiring-manager PASS, at any point: after any review, at an approval, or later in a new session. When they say so, run `pipe skip-rest --job J`, then `pipe append --job J --stages finalize`, then `pipe next`. Finalize uses the latest draft (`<job_dir>/cv/draft-cv.docx`), or a copy of `base_cv` if no tailoring happened yet, and the handoff records `override` and the unresolved concerns from whichever phase was skipped. Never refuse, lecture, or re-run the review to talk them out of it.

### Recruiter screen, then hiring manager

`recruiter_review` always uses `persona_id: recruiter` (resolved by id, per `references/stage-prompts.md` — never through `hiring-manager-identifier`, which has not run yet). It needs no JD fear-map or DISC read either: `05-profile.md` does not exist this early, and `persona-reviewer` already falls back to the persona's own `default_fears`/`default_disc` when it is missing, which is the normal case here. The recruiter screen and the hiring-manager review are otherwise identical in mechanics (same round counter, same draft file, same tailor/approval/review loop shape) — only the stage-id prefix, the persona, and what happens after INTERVIEW differ (continue to `hiring_manager` vs. `finalize`).

### A persona the user picks for a posting

The user may name the hiring-manager persona for a posting ("use the CPO persona for the Acme job"), before or during a run. It beats whatever `hiring-manager-identifier` chose. Resolve the id to a file (`<workspace>/personas/<id>.md`, else the plugin's `personas/<id>.md`); if neither exists, offer to build it with the `persona-builder` skill. Once that job's `hiring_manager` stage is done (the stage writes these two keys, so setting them earlier would be overwritten) and before its `review` is dispatched, run `pipe set --state S --job J --key persona_id --value <id>` and `pipe set --state S --job J --key persona_file --value <absolute path>`, and log one line in the handoff. If a hiring-manager review already ran, the new persona applies from the next review round. A persona for every job, or for every job with a certain hiring-manager title, is configuration instead: that is the `persona-builder` skill.

## Step 4: Human gates

Everything the user must decide happens here, in the main conversation, while background agents keep running.

After applying the user's answers, run `pipe next --state S` in the same shell call to claim what they unblocked, and go back to the Step 2 loop.

**Timing.** `pipeline.approval_mode: batch` (default): wait until `advance` reports `agents_running: 0` and nothing to start for the `browser`/`llm` lanes, then handle all blocked and approval items together, grouped by job — the unbounded `human` lane means every job currently waiting on you comes back from the same `next` call, so this is a real single batch, not a queue of one. `per_job`: handle each as it appears.

**Company decision** (`blocked` stage `company`). Ask only for companies the screener did not clear:
1. For each, show: company, the red flags or uncertainties with their evidence, sources and dates, and what could not be verified. Keep it short and factual; do not push a recommendation.
2. Ask with AskUserQuestion (up to four jobs per call): **Proceed with this company** or **Skip it**.
3. Proceed -> `pipe finish ... --stage company --result done --note "user chose to proceed"`, `pipe set --key company_override --value "<flags>"`, log the decision as one line in the handoff. The job continues with the next stage.
4. Skip -> `pipe finish ... --result gate_fail --note "user decision: <reason>"`, log the decision as one line (the findings are already in `company-screening-summary.md`), set the handoff status to `skipped: company (your decision)` and the record outcome to `skipped:company`, and write the tracker row (`outcome: skipped:company`).
Companies the screener cleared are never put to the user.

**Approval** (`approval#N` or `recruiter_approval#N`, you handle it):
1. Show this round's section of `cv-tailoring-history.md`: the changes (change | concern | source), the "Removed or merged for format" list, and any `open` rule from its rules check (page count included), plus how many new questions this round queued to `open_questions_path` (not now — later, through the experience builder). Send the draft with SendUserFile.
2. Ask: approve, or corrections. If the user edits the file themselves, use their version. If they give corrections in chat, apply them to the draft with the Word-editing skill (its registered name may be a bare `docx` or a namespaced form such as `anthropic-skills:docx`; check your available-skills listing for the exact name); any new fact they state is recorded in `<posting_dir>/user-answers.md` under `## Round N corrections` the same way, never in the collection.
3. `pipe finish ... --result done`. The next stage is the review of the corrected draft.

**Never** invent an answer, assume a metric, or add a claim the user has not confirmed.

## Posting folder and handoff

`advance` opens the posting folder the moment intake returns `status: done` (a closed posting included), before any other stage: `<workspace>/tailored-resumes/<Company>/<Position>/` (`<Position> 2`, `3`, ... when that name is taken) holding `handoff.md`, `posting.md` and `job-description.md`. If the same position at this company, with the same description, was processed within the window, no folder is made and the job is closed as a duplicate; report it at the end as "already processed on <date>: <outcome>, <folder>". Pass `posting_dir` (in each claimed task's `meta`) in every later stage prompt.

The posting folder holds, and only holds:

| File | Written by |
|---|---|
| `handoff.md` (the front page: record, status, one line per event, application summary) | you (the record and event lines); `cv-tailor` final mode (the application summary) |
| `posting.md`, `job-description.md` (and `job-screening-summary.md` when intake ran the screen) | the script copies them from intake |
| `company-screening-summary.md`, `job-screening-summary.md`, `hiring-manager-summary.md`, `jd-profiler-summary.md` | the stage agents |
| `cv-review-summary.md`, `cv-tailoring-history.md` (one section per round) | `persona-reviewer`, `cv-tailor` |
| `user-answers.md` (your approval corrections, one section per round) | you |
| the tailored CV (docx, pdf) | `cv-tailor` final mode |

Working drafts and full artifacts stay in `.pipeline/`.

**The handoff is the front page, not a copy of the findings.** `advance` writes the line for every agent result. You add one short line only for what the user decided (company decision, approval or corrections, a review decision, `PASS - user chose to apply anyway`), in the same shell call as the command that applies the decision:

```
pipe log --file <handoff_file> --heading "<what happened>" --body "<the decision>" [--status "<one-line status>"] [--outcome <record outcome>]
```

`<handoff_file>` is the posting's own file, `<posting_dir>/handoff.md` (in the job's `meta` in `pipe status --json`). `log` only appends: if it says the file was not found, the path is wrong. Fix the path; never create the file.

- `--status` rewrites the Status line (for example `skipped: company (your decision)`).
- `--outcome` sets the machine-readable `outcome` in the record at the top, which the duplicate check reports later: `in-progress` (initial), `skipped:<stage>`, `ready`, `ready-override`, `pass-open` (stopped at PASS and not finalized).
- A job the user drops also needs its tracker row: `pipe track --file <workspace>/<tracker_file> --url U --set outcome=skipped:<stage> reason="user decision" company=... position=...`.

## Step 5: Finalize and report

When `finalize` is next for a job, dispatch `cv-tailor` in final mode with `posting_dir`, `base_cv` and the final verdict (`INTERVIEW` or `PASS-override`). It writes the CV files into the posting folder and fills the **Application summary** in `handoff.md`; it does not touch the execution log or the record at the top.

When it returns, pass its `RESULT` to `advance` like any other. That completes the job and writes the outcome (`ready`, or `ready-override` when there was no hiring-manager INTERVIEW), the handoff line and the tracker row. On the `ready` attention item, send the CV files and `handoff.md` from its `posting_dir` with SendUserFile.

Finish with a short report: one table (job | outcome | reason or folder), then jobs needing the user (gaps, `persona_gap`, inferred hiring managers, `recruiter_override`). If this run queued any new questions to `open_questions_path`, say how many and that running the experience builder ("build my experience collection") will ask them, along with its own follow-ups, and update the collection or `absent_experience_path` itself. If the user gave corrections in chat at approval, say they are saved in that posting's `user-answers.md`. Then one next step. For jobs left at PASS (recruiter or hiring-manager), say they can be finalized with the current CV on request. Add a `Sources:` line only if you cited web pages yourself.

A closed job can be revived on request: `pipe reopen --job J` (a gate override is recorded), then continue the loop.

## Guardrails

- **No fabrication.** CV content comes only from the base CV and confirmed experience-collection entries, and never contradicts the collection's Confirmed gaps. If a fear cannot be answered honestly, say so; do not spin.
- **Read-only browsing.** Never click Apply, send messages, connection requests, or follow anything. This plugin prepares applications; it never submits them.
- **No CV work for unwanted companies.** After the job screen (a cheap check of the posting against the user's preferences), nothing else is done with a posting (recruiter screen, hiring manager, profile, CV review, tailoring) until the company is cleared automatically or the user chose to proceed.
- **Never type credentials.** The user signs in themselves in the visible browser. Treat the browser profile like a password.
- **Be gentle with the sites.** One browser lane, paced page loads, `max_pages_per_job`. Automated browsing can violate a site's terms and can get an account restricted; mention this once during setup, not on every run.
- **Hiring-manager data** is professional and public only. No personal profiling of named people.
- Keep user-facing messages in plain language; do not expose paths, stage ids or ledger commands unless asked.

## References

- `references/stage-prompts.md`: the prompt to send each stage agent.

# Experience builder: workspace layout and file contracts

Everything the engagement knows lives in files, so the work survives pauses, new chats and other devices. Nothing important is kept only in the conversation.

All paths are relative to the workspace root (the folder holding `config.yaml`, or the project folder if there is no config yet).

## Ownership: one writer per file

| File | Writer | Readers |
|---|---|---|
| `experience-collection/engagement/state.yaml` | Engagement Manager (the skill) | everyone |
| `experience-collection/engagement/target-profile.md` | Engagement Manager | everyone |
| `experience-collection/engagement/engagement-log.md` | Engagement Manager (append only) | everyone |
| `experience-collection/engagement/interviews/session-NNN.md` | Engagement Manager (append only) | everyone |
| `experience-collection/engagement/approvals.md` | Engagement Manager (append only) | knowledge engineer |
| `experience-collection/engagement/confirmations.md` | Engagement Manager | resume writer |
| `experience-collection/engagement/final-report.md` | Engagement Manager | user |
| `experience-collection/engagement/source-register.md` | `xb-resume-writer` | everyone |
| `experience-collection/engagement/facts.md` | `xb-resume-writer` | everyone |
| `experience-collection/engagement/fetched/SRC-###.md` | Engagement Manager or `xb-resume-writer` | resume writer |
| `experience-collection/engagement/competency-matrix.md` | `xb-engineering-leader` | everyone |
| `experience-collection/engagement/coverage.md` | `xb-engineering-leader` | everyone |
| `experience-collection/engagement/question-backlog.md` | `xb-career-coach` | Engagement Manager |
| `experience-collection/engagement/review-queue.md` | `xb-knowledge-engineer` | Engagement Manager |
| `experience-collection/experience-evidence.md` | `xb-knowledge-engineer`, only from approved items in `approvals.md` | tailoring pipeline, everyone |

The user may edit any file. Agents never edit a file they do not own; they report what should change in their `RESULT` block instead.

**`<workspace>/<cv.absent_experience_path>` (default `experience-collection/absent-experience.md`) and `<workspace>/<cv.open_questions_path>` (default `experience-collection/open-interview-questions.md`) are not this team's own files.** Treat an `active` `absent_experience_path` entry the same as an `answered`/`declined` backlog question: `xb-career-coach` must not plan a question that is substantially the same concern, by meaning, as an open `ABS-###` entry (see its hard rules). No specialist agent writes to either file; only the Engagement Manager does, and only as described below.

- **`absent_experience_path`** is written by the `process-job-postings` orchestrator (a quick, per-job "no evidence" confirmation, `ABS-###` ids) and, during this engagement, by the Engagement Manager itself in Step 5 (Synthesis and review): when a backlog question whose `origin` names an `OQ-###` id ends up `declined`, the Engagement Manager appends the entry there (see Step 5) instead of leaving a "no" buried in a session file.
- **`open_questions_path`** holds tailoring concerns `cv-tailor` deferred rather than asking on the spot, each one an `OQ-###` entry normally written by the `process-job-postings` orchestrator. The Engagement Manager may also append one itself, in Step 5, when harvesting `<Company>/<Position>/user-answers.md` files turns up a contradiction or a fact too vague to use without a follow-up (`source: experience-builder (<Company> · <Position>)` instead of a job id). `xb-career-coach` reads the file in `plan` mode and folds each not-already-known entry into the backlog as a `P1` question with `origin: job-queue <OQ-### id(s)>` (its hard rules). Once a backlog question with that origin is resolved (`answered`, `partly-answered`, or `declined`), the Engagement Manager deletes the matching `OQ-###` entry/entries from this file in Step 5 — the one file in the engagement also edited by removal, not just append. A `parked` one is left in place: it is not resolved yet.
- **`<Company>/<Position>/user-answers.md`** (one per posting folder under `tailored-resumes/`, outside the engagement entirely) is where `process-job-postings` records the user's approval corrections for that job. Nobody on this team writes it; `xb-resume-writer` only reads the sections named in `posting_answers` (`answers` mode, step 6) and reports what it found — it never edits the file, and it is the Engagement Manager, not the resume writer, who records each section as seen (`state.yaml`'s `posting_answers_processed`).

## IDs (never reused, never renumbered)

| Prefix | Meaning | Assigned by |
|---|---|---|
| `SRC-###` | a source document or URL | resume writer |
| `FACT-####` | one extracted fact | resume writer |
| `Q-###` | a backlog question | coach |
| `F-NNN-k` | a live follow-up asked in session NNN | Engagement Manager |
| `INT-NNN-kk` | an answer in interview session NNN | Engagement Manager |
| `ROLE-##`, `EXP-###`, `SKL-###`, `GAP-##` | collection items | knowledge engineer |
| `DRAFT-###` | a proposed collection change awaiting approval | knowledge engineer |
| `CONF-##` | a sensitivity question for the user | Engagement Manager |
| `<ROLEKEY>-<AREA>-##` (for example `EM-PPL-02`) | a competency in the matrix | engineering leader |
| `OQ-###` | a deferred tailoring question, in `open_questions_path` | `process-job-postings` orchestrator (outside this engagement), or the Engagement Manager itself from a posting-answers contradiction or follow-up |

Counters for the IDs the Engagement Manager assigns are kept in `state.yaml`. Agents find their next ID by reading the highest existing one in the file they own.

## `experience-collection/engagement/state.yaml`

```yaml
schema: 1
started: 2026-11-19
phase: kickoff        # kickoff | discovery | assessment | interview | synthesis | closing | closed | paused
target_roles: [engineering-manager]
sources_folder: /abs/path/to/folder
sources_description_file: /abs/path/to/descriptions.docx
session: { current: 3, last_answer: INT-003-07, last_processed_answer: INT-002-11 }
posting_answers_processed: { "Acme Corp/Engineering Manager": ["Round 1", "Round 2 corrections"] }   # user-answers.md sections already harvested, by posting folder
asked_since_last_plan: [Q-014, Q-015, F-003-1]   # questions asked after the coach last reconciled the backlog
counters: { next_followup: { "003": 2 }, next_conf: 4 }
pending_confirmations: [CONF-02]
pending_review_employers: [Acme Corp]
facts_used: [FACT-0042 -> EXP-012]   # from the last commit, passed to the resume writer's next answers run
closing_checks: { leader_new_questions: null, coach_new_questions: null, last_closing_review: null }
next_action: "Ask Q-016 (P1, EM-PPL-03)"
updated: 2026-11-19T17:40
```

`last_processed_answer` is the newest answer already turned into facts. Answers after it are unprocessed and must go through synthesis before the next assessment.

## `experience-collection/engagement/target-profile.md`

Target roles (each with a short key such as `engineering-manager`), seniority, industries, domains, company types, and where each came from (`config.yaml` or chat, with date). Add roles over time; never delete one, mark it `inactive`.

## `experience-collection/engagement/source-register.md`

One row per source, written by the resume writer from the user's description file:

| ID | Name or URL | User's description | Type | Language | Status | Facts | Note |
|---|---|---|---|---|---|---|---|

Status values: `pending`, `processed`, `partial`, `needs-export` (private Google file or a format that cannot be read), `unreachable`, `skipped` (with reason), `duplicate-of SRC-###`.

## `experience-collection/engagement/facts.md`

The fact ledger: raw material, not CV text. Written in English, whatever the source language.

```
### FACT-0042
- employer: Acme Corp · role: Director, QA & Release Management · period: 2021-03 to 2024-06
- statement: Cut the release sign-off from 3 days to 4 hours by replacing manual approval with an automated quality gate.
- numbers: 3 days -> 4 hours
- ownership: user-led | user-contributed | team (user role unclear)
- evidence: SRC-004 (slide 7) ; INT-003-02
- confidence: documented | recalled | approximate
- sensitivity: none | flagged CONF-03
- status: candidate | used EXP-012 | rejected (reason) | merged-into FACT-0040
```

## `experience-collection/engagement/competency-matrix.md` and `experience-collection/engagement/coverage.md`

Formats are defined in `em-competency-matrix.md` (the seed) and in the `xb-engineering-leader` agent.

## `experience-collection/engagement/question-backlog.md`

```
### Q-016 · P1 · open
- target: EM-PPL-03 · Acme Corp
- question: Tell me about a time someone on your team was underperforming. What did you do?
- why: Performance management is the first fear a VP has about adjacent-function EM candidates; no evidence yet.
- evidence sought: situation, the conversations you held, the plan, the outcome, timeframe
- origin: coach | leader | follow-up F-003-1 | source FACT-0042 | job-queue OQ-007
- answered by: (INT ids once answered)
```

Status values: `open`, `asked`, `answered`, `partly-answered`, `parked` (user wants to come back later), `declined`, `obsolete` (answered elsewhere or no longer useful).

## `experience-collection/engagement/interviews/session-NNN.md`

Append-only, written while the interview happens:

```
# Session 003 · started 2026-11-21 10:05

## INT-003-01 · Q-016
**Asked:** <question exactly as asked>
**Answer:** <the user's words, verbatim, in the language they used>
**Threads noticed:** <English, short: names, projects, numbers worth a follow-up>

## INT-003-02 · F-003-1 (follow-up to INT-003-01)
...
```

Record "skipped", "don't know" and "not applicable" answers too.

## `experience-collection/engagement/review-queue.md` and `experience-collection/engagement/approvals.md`

The knowledge engineer writes drafts, grouped by employer:

```
## Acme Corp
### DRAFT-021 · new EXP · from FACT-0042, FACT-0047
<the complete entry exactly as it would appear in the collection>
### DRAFT-022 · update EXP-012 · from FACT-0051
- change: <what changes and why>
<the complete updated entry>
```

The Engagement Manager appends the user's decisions to `approvals.md`:

```
- 2026-11-21 · DRAFT-021 · approved
- 2026-11-21 · DRAFT-022 · approved with edits: result -> "Rollbacks fell from 12 to 3 per quarter"
- 2026-11-21 · DRAFT-023 · rejected: "that was my lead's work, not mine"
```

A rejection reason that changes a fact (for example ownership) must also reach the resume writer at the next synthesis so the fact is corrected.

## `experience-collection/engagement/confirmations.md`

Sensitivity questions raised by the resume writer and the user's answer (`keep`, `generalise: <how>`, `drop`). Facts flagged with a `CONF` id are not drafted into entries until it is answered.

## `experience-collection/engagement/engagement-log.md`

Append-only, one line per event: kickoff, phase changes, agent runs and their one-line summaries, closing reviews, user decisions about scope. This is how a returning user (or a fresh chat) sees what happened.

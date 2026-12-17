# job-application-assistant

Paste one or more job-posting links. For each one the plugin screens the role and the company against your preferences, runs your CV past a **recruiter screen** first (the same literal, keyword-and-timeline read a real recruiter gives before anything reaches a hiring manager), works out who the hiring manager probably is, analyzes the posting's fears and style, reviews the recruiter-cleared CV **as that hiring manager's persona**, tailors the CV (with your approval, from verified facts only) until the persona would invite you to interview, then packages the CV and a handoff note.

It prepares applications. It never submits them.

It also builds the fact base the tailor uses: the **experience builder** reads your career documents, interviews you, and writes `experience-evidence.md` with your approval (see below).

## How a run works

```
links ──> intake ──> job screen ──> company screen ──> recruiter screen ──> hiring manager ──> JD profile ──> persona review
          (browser)  (text only)    (browser)          (your base CV)        (text only)        (fears+DISC)        │
                         │               │                   │                                                     ├─ INTERVIEW ─> finalize (docx, pdf, handoff)
                      gate: skip      gate: skip        ├─ INTERVIEW ─> hiring manager                             └─ PASS ─> tailor (+ your tailoring rules) ─> you approve ─> review again
                                                         └─ PASS ─> tailor ─> you approve ─> screen again
```

The job screen runs first, by the same agent that captures the posting: a posting that misses your role preferences is closed before any time is spent researching the employer. A company that passes screening continues automatically; one with red flags, or one the screener is unsure about, waits for your decision (proceed or skip) before any CV work. The recruiter screen runs on your base CV before the hiring-manager persona ever sees it; only once it reaches INTERVIEW (or you choose to proceed past it) does hiring-manager identification and the persona-specific tailoring loop begin, continuing from whatever draft the recruiter loop produced. Postings flow independently (assembly line): while posting 1 is being reviewed, posting 2 is in company research and posting 3 in intake. The browser stages (intake and company research) share one browser, so they run one at a time; text-only stages run in parallel. A small script (`scripts/pipeline.py`) keeps the ledger and decides what may start next, so scheduling does not depend on the model's memory.

## Components

| Type | Name | Purpose |
|---|---|---|
| Skill | `setup` | One-time: workspace in the project folder, `config.yaml` from an interview, experience-collection template, base-CV naming rule, site sign-ins |
| Skill | `process-job-postings` | The orchestrator: scheduler loop, gates, approvals, report |
| Skill | `experience-builder` | Engagement Manager for the experience team: reads your documents, interviews you (pause and resume any time), and writes approved entries into `experience-evidence.md` |
| Skill | `persona-builder` | Builds a reviewer persona for any position, shows it to you for approval, and uses it as the hiring manager (always, for matching titles, as the fallback or for one posting) or as the recruiter |
| Skill | `jd-review-low-risk-hire-method` | JD fear map |
| Skill | `jd-disc-analysis` | JD DISC read |
| Agents | `posting-intake`, `job-screener`, `company-screener`, `hiring-manager-identifier`, `jd-profiler`, `persona-reviewer`, `cv-tailor` | One pipeline stage each |
| Agent | `job-market-researcher` | Once per workspace (not per job), every `job_market_overview.refresh_months` (default 6): researches current hiring-market conditions for your country/function/seniority and writes `job-market-overview.md`, which the recruiter persona uses to judge CV gaps and tenure against real conditions |
| Agents | `xb-resume-writer`, `xb-engineering-leader`, `xb-career-coach`, `xb-knowledge-engineer` | The experience team: fact extraction, competency mapping, interview planning, collection writing |
| Script | `scripts/migrate_workspace.py` | Moves a workspace from the flat layout used before 0.7.0 to the current one (preview first, `--apply` to move) |
| Script | `scripts/experience.py` | Full-text search over `experience-evidence.md` for the CV tailor, plus its Confirmed gaps |
| Script | `scripts/validate_experience.py` | Checks `experience-evidence.md` against its format |
| Data | `personas/` | `recruiter` (fixed first phase), `vp-of-engineering`, `director-of-engineering`, `cto`, `pmo-director`, plus a template |
| Data | `schemas/config.schema.json` | Validates your `config.yaml` |
| MCP | `job-browser` (`.mcp.json`) | Playwright browser with a persistent profile (only needed if `browser.provider: playwright`) |
| Dev | `tests/` | Unit tests for the scheduler script, the duplicate check and the eval harness |
| Dev | `evals/` | Behaviour evals: run a stage agent on fixture inputs with a chosen model and grade the result; compare models or prompt versions |
| Dev | `tools/package.py` | Builds the shareable `.plugin` file without the dev folders |

## Getting started

1. Install the plugin and ask to set up the job application assistant. The `setup` skill sets up your project folder, interviews you for `config.yaml`, and signs you in to the job sites. You then add your base CV (a Word file whose name ends with `base-cv`) to `tailored-resumes/` and fill in `experience-evidence.md` yourself, or ask the experience builder to do it with you (see below).
2. Paste job links and approve the drafts when asked. Processing never stops to ask you new questions: anything the tailor can't answer from your experience collection is queued, and you clear the queue later by asking the experience builder.
3. Open `tailored-resumes/<Company>/<Position>/handoff.md` for each job. It is the front page: the status, one line per step with the summary file to open (company, job, hiring manager, JD profile, CV reviews, tailoring history, your decisions) and, once the CV is packaged, a summary with interview preparation. The saved posting is in the same folder as `job-description.md`. A posting you already processed within 60 days (same link, or same position and description) is skipped and reported as already processed; a changed or older one gets a new folder such as `Engineering Manager 2`. The tailored CV (docx, pdf) is in the same folder. The verdict is advice: you can apply with the tailored CV even on PASS, and the handoff records that.

Requirements: Python 3 (scheduler, validator; the validator also needs `pyyaml` and `jsonschema`), Node/`npx` for the Playwright browser, and LibreOffice (`soffice`) for PDF export and page-count checks — required, not optional; `cv-tailor` never falls back to driving Microsoft Word. `pandoc` (or `python-docx`) and `poppler` (`pdftoppm`) are recommended for text extraction and visual QC. The `setup` skill checks for all of these and offers to install the missing ones; `process-job-postings` checks again and refuses to run without `soffice`. On macOS, `setup` also verifies LibreOffice actually renders the right fonts headless (`scripts/check_fonts.py`) rather than silently substituting a fallback, which would throw off page counts, and offers a project-local fix (a generated `fonts.conf` plus a `FONTCONFIG_FILE` entry in `.claude/settings.local.json`) if it doesn't.

## Your workspace

```
your project folder/
├── config.yaml, config.schema.json, README.md
├── personas/                    your own reviewer personas
├── experience-collection/
│   ├── experience-evidence.md   the facts your CV may draw on
│   ├── absent-experience.md     confirmed "no evidence" answers
│   ├── open-interview-questions.md
│   └── engagement/              the experience builder's working files and interviews
└── tailored-resumes/
    ├── <name>-base-cv.docx
    ├── tailoring-rules.md, handoff-template.md, job-market-overview.md, tracker.csv
    └── <Company>/<Position>/    one folder per job posting
```

A workspace created before 0.7.0 has these files in its root. The plugin notices on the next run, shows you what will move and asks before moving anything.

## Building your experience collection

Say "build my experience collection". The experience builder works like a small consulting team led by an Engagement Manager:

1. **Kickoff:** reads your `config.yaml` (or asks about target roles), then asks for the folder with your documents and a short description file (one line per file; URLs for remote resources such as Google Docs).
2. **Discovery:** the resume writer reads every source, including ones in Russian, and extracts facts in English with their evidence.
3. **Assessment:** the engineering leader maps the facts against a competency matrix for each target role, rating them the way a sceptical hiring manager would, and points out gaps and hidden strengths; the career coach turns them into a prioritised question backlog.
4. **Interview:** one question at a time, with as many follow-ups as are worth asking. Every answer is saved the moment you give it, so you can stop any time and resume later in any chat ("continue my experience interview").
5. **Review:** you approve, edit or reject drafted entries per employer; only approved ones are written to the collection.
6. **Closing:** the work ends when a fresh review by the leader and the coach finds no valuable question left. You get a final report with coverage, confirmed gaps and ideas for closing them.

Add new documents or a new target role at any time; the team processes only what is new. This is separate from `absent-experience.md` and `open-interview-questions.md` below: those record quick per-job tailoring outcomes, not a full interview - though the experience builder will ask whatever is still queued in the second one, "are there more questions for me" included.

The experience builder also reads every posting's `user-answers.md` (your approval corrections from job processing), on its own at the start of each session and on request ("check my job answers"): new information goes toward a drafted entry same as any interview answer; a contradiction or an answer too vague to use gets a follow-up question queued in `open-interview-questions.md` instead of being guessed at; and if a posting shows `cv-tailor` asking about something already on file, it tells you plainly rather than fixing or hiding it - that's a sign worth deciding whether `cv-tailor`'s own search needs a look.

## Things to know

- **Honesty guard.** The tailor may only use the base CV and verified experience-collection entries, and never claims anything listed under Confirmed gaps. Only you and the experience builder (with your approval of each entry) write `experience-evidence.md`; the tailoring pipeline never edits it.
- **Job processing never pauses to ask you something new.** A concern `cv-tailor` can't answer from `experience-evidence.md` or `absent-experience.md` is queued in `open-interview-questions.md` instead, and the job keeps moving with whatever it already has. Say "build my experience collection" (or "are there more questions for me") any time to have the experience builder ask everything queued, plus its own follow-ups; your answers update `experience-evidence.md` or `absent-experience.md`, and each answered question is cleared from the queue.
- **A confirmed "no" is only asked once.** Once a queued question is declined, the experience builder records it in `absent-experience.md` itself. Before queuing any gap as a question, `cv-tailor` checks `experience-evidence.md` (a "yes"), then `absent-experience.md` (a confirmed "no"), then `open-interview-questions.md` (already queued); only a concern that matches none of the three is queued again.
- **Sign-in material is a credential.** The Playwright profile lives in the hidden folder `.browser-profile/` inside your workspace and is already in the workspace `.gitignore`. It is one browser profile holding your sign-ins for every site at once, and it is updated as you sign in. Never push or sync it; run `git init` only after checking the `.gitignore` is in place.
- **Site terms.** Automated browsing of LinkedIn and Glassdoor can violate their terms and can get an account restricted. The plugin is read-only and paced; the risk is yours. Per job it opens at most two LinkedIn pages: the posting itself, and the company's About page to read the company size (skipped when the company is already cached). If the About page shows no size, the company is treated as having fewer than 10 employees, and the findings say so.
- **Personas are heuristic archetypes, not verified profiles.** Each one is a reasoned guess at what that kind of reviewer looks for and fears, written once and used as-is: treat every verdict as a reasoned guess, not a certainty.
- **A team in another timezone is never itself a mismatch.** Set `preferences.work_hours` (home timezone plus an acceptable local-clock window) and `job-screener` only fails a posting when it actually states or clearly implies required hours that would fall outside that window - a company simply being distributed or based elsewhere, with nothing said about hours, is a silent pass. Omit the field entirely to skip this check.
- **Recurring concerns you've decided are non-issues can be switched off.** `cv.ignored_concerns` in `config.yaml` is a free-text list, in your own words, of fears or must-haves a persona review would otherwise raise but that you never want to block a job, cost a tailoring round, or get asked about (a degree you don't hold, a hiring manager reading QA/test leadership as not "real" engineering leadership, etc.). `persona-reviewer` matches each entry by meaning, drops it before the verdict, and leaves only a traceability note in the full review file. Say "add an exception" or ask the `setup` skill to add one.
- **The recruiter screen is calibrated to the current market, not a fixed assumption.** Before the first run (and again every `job_market_overview.refresh_months`), the plugin researches current hiring pace, layoffs and typical active-search length for your own country, target role and seniority, and writes `job-market-overview.md`. The recruiter persona reads it to judge how much of a gap or how short a tenure pattern is actually unremarkable right now, instead of applying a fixed, dated rule of thumb. Set `job_market_overview.enabled: false` to turn this off.

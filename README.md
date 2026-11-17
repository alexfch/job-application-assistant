# job-application-assistant

Paste one or more job-posting links. For each one the plugin screens the role and the company against your preferences, works out who the hiring manager probably is, analyzes the posting's fears and style, reviews your CV **as that hiring manager's persona**, tailors the CV (with your approval, from verified facts only) until the persona would invite you to interview, then packages the CV and a handoff note.

It prepares applications. It never submits them.

## How a run works

```
links ──> intake ──> company screen ──> job screen ──> hiring manager ──> JD profile ──> persona review
          (browser)   (browser)          (text only)     (text only)       (fears+DISC)        │
                         │               │                                                    ├─ INTERVIEW ─> finalize (docx, pdf, handoff)
                      gate: skip      gate: skip                                              └─ PASS ─> tailor (+ your tailoring rules) ─> you approve ─> review again
```

A company that passes screening continues automatically; one with red flags, or one the screener is unsure about, waits for your decision (proceed or skip) before any posting analysis. Postings flow independently (assembly line): while posting 1 is being reviewed, posting 2 is in company research and posting 3 in intake. The browser stages (intake and company research) share one browser, so they run one at a time; text-only stages run in parallel. A small script (`scripts/pipeline.py`) keeps the ledger and decides what may start next, so scheduling does not depend on the model's memory.

## Components

| Type | Name | Purpose |
|---|---|---|
| Skill | `setup` | One-time: workspace in the project folder, `config.yaml` from an interview, experience-collection template, base-CV naming rule, site sign-ins |
| Skill | `process-job-postings` | The orchestrator: scheduler loop, gates, approvals, report |
| Skill | `jd-review-low-risk-hire-method` | JD fear map |
| Skill | `jd-disc-analysis` | JD DISC read |
| Agents | `posting-intake`, `job-screener`, `company-screener`, `hiring-manager-identifier`, `jd-profiler`, `persona-reviewer`, `cv-tailor` | One pipeline stage each |
| Data | `personas/` | `vp-of-engineering`, `director-of-engineering`, `cto`, `pmo-director`, plus a template |
| Data | `schemas/config.schema.json` | Validates your `config.yaml` |
| MCP | `job-browser` (`.mcp.json`) | Playwright browser with a persistent profile (only needed if `browser.provider: playwright`) |
| Dev | `tests/` | Unit tests for the scheduler script, the duplicate check and the eval harness |
| Dev | `evals/` | Behaviour evals: run a stage agent on fixture inputs with a chosen model and grade the result; compare models or prompt versions |
| Dev | `tools/package.py` | Builds the shareable `.plugin` file without the dev folders |

## Getting started

1. Install the plugin and ask to set up the job application assistant. The `setup` skill sets up your project folder, interviews you for `config.yaml`, and signs you in to the job sites. You then add your base CV (a Word file whose name ends with `base-cv`) and fill in `experience-collection.md` yourself.
2. Paste job links. Answer the batched CV questions and approve the drafts when asked.
3. Open `<COMPANY>/<Position>/handoff.md` for each job. It is the front page: the status, one line per step with the summary file to open (company, job, hiring manager, JD profile, CV reviews, tailoring history, your decisions) and, once the CV is packaged, a summary with interview preparation. The saved posting is in the same folder as `job-description.md`. A posting you already processed within 60 days (same link, or same position and description) is skipped and reported as already processed; a changed or older one gets a new folder such as `Engineering Manager 2`. The tailored CV (docx, pdf) is in the same folder. The verdict is advice: you can apply with the tailored CV even on PASS, and the handoff records that.

Requirements: Python 3 (scheduler, validator; the validator also needs `pyyaml` and `jsonschema`), Node/`npx` for the Playwright browser, and LibreOffice or equivalent for PDF export.

## Things to know

- **Honesty guard.** The tailor may only use the base CV and verified experience-collection entries. Gaps become questions for you, never invented claims. The plugin never edits `experience-collection.md`; your chat answers are saved in that posting's `user-answers.md`, with ready-to-paste entries if you want to add them yourself.
- **Sign-in material is a credential.** The Playwright profile lives in the hidden folder `.browser-profile/` inside your workspace and is already in the workspace `.gitignore`. It is one browser profile holding your sign-ins for every site at once, and it is updated as you sign in. Never push or sync it; run `git init` only after checking the `.gitignore` is in place.
- **Site terms.** Automated browsing of LinkedIn and Glassdoor can violate their terms and can get an account restricted. The plugin is read-only and paced; the risk is yours. Per job it opens at most two LinkedIn pages: the posting itself, and the company's About page to read the company size (skipped when the company is already cached). If the About page shows no size, the company is treated as having fewer than 10 employees, and the findings say so.
- **Personas are archetypes, not predictions.** Record real recruiter and interview feedback in each persona's calibration log.
- `director-of-engineering`, `cto` and `pmo-director` are drafts: calibrate each against real feedback. A `recruiter-screen` persona does not exist yet.

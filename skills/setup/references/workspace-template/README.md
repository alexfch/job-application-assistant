# Job application workspace

Created by the job-application-assistant plugin. Paste job-posting links in chat to run the pipeline.

## In the root

| Path | What it is |
|---|---|
| `config.yaml` | Your preferences and settings (validated by `config.schema.json`) |
| `experience-collection/` | What you have done: the facts the CV may draw on, and the work of collecting them |
| `tailored-resumes/` | What the plugin makes of it: your base CV, the tailoring rules, and one folder per job posting |
| `personas/` | Your own reviewer personas, `<id>.md`. They add to or override the plugin's built-in ones. Ask "build a persona for a <position>" to create one |
| `.pipeline/<run>/` | Working files per run: stage artifacts, review rounds, CV drafts, cached company research. Safe to inspect; not tracked by git |

## `experience-collection/`

| Path | What it is |
|---|---|
| `experience-evidence.md` | Your verified facts the CV may draw on. Filled in by you or by the experience builder ("build my experience collection"), which adds entries only after you approve them. The tailoring pipeline only reads it |
| `absent-experience.md` | Confirmed "no evidence" answers, written by the plugin itself (or by the experience builder, once you decline a queued question) so another job never asks the same thing twice. You can edit it too |
| `open-interview-questions.md` | Tailoring concerns a job's `cv-tailor` round couldn't answer, queued here instead of asked on the spot - job processing never stops to wait for you. Say "build my experience collection" (or "are there more questions for me") any time to have the experience builder ask them, plus its own follow-ups, and clear each one as it's answered |
| `engagement/` | Created by the experience builder: its plan and progress (`state.yaml`, `engagement-log.md`), your source register, the extracted facts, the competency matrix and coverage map, the question backlog, every interview session word for word, drafts awaiting your approval, and the final report. This is what lets an interview stop and resume in any chat |

## `tailored-resumes/`

| Path | What it is |
|---|---|
| `<anything>base-cv.docx` | Your base CV. You provide it; the file name must end with `base-cv`, for example `Jane Doe. Engineering Manager-base-cv.docx`. Never edited by the pipeline; each job works on a copy |
| `tailoring-rules.md` | How the tailor writes and lays out your CV (bullet style, page limit, what may and may not change, how to cut). Defaults only: check and update them. Only you edit it; the tailor follows it |
| `tracker.csv` | One row per posting: outcome and reason (including skipped ones) |
| `job-market-overview.md` | Current hiring-market research (pace, layoffs, typical active-search length) for your country/role/seniority. Built automatically before the first run and refreshed every `job_market_overview.refresh_months` (default 6); the recruiter screen reads it. You can read it, but don't edit it - it is replaced wholesale on each refresh |
| `handoff-template.md` | Template filled in for each posting's handoff |
| `<Company>/<Position>/` | One folder per posting, created when the posting is first processed (`<Position> 2` if the name is taken). Open `handoff.md` first: status, one line per step, and once packaged the application summary. Also here: `posting.md` and `job-description.md` (the saved posting), one summary file per stage (`company-screening-summary.md`, `job-screening-summary.md`, `hiring-manager-summary.md`, `jd-profiler-summary.md`, `cv-review-summary.md`, `cv-tailoring-history.md`), `user-answers.md` (your approval corrections) and, once packaged, the tailored CV (docx, pdf). A posting already processed within `pipeline.duplicate_window_days` is skipped, not re-run |

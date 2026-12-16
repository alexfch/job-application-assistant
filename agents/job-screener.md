---
name: job-screener
description: |
  Stage agent for the process-job-postings pipeline. Evaluates one captured job posting against the user's role preferences (title, seniority, work mode, location, working hours, compensation, team shape, deal-breakers) and stated knock-out requirements, then returns a pass, fail or flag gate. Uses no browser. Normally the posting-intake agent follows these instructions itself right after capturing a posting; this agent runs when that did not happen. Runs only when dispatched by the orchestrator.

  <example>
  Context: Intake finished for job-004
  user: "Run stage job_screen for job-004, job_dir .pipeline/run-1/job-004"
  assistant: "I'll use the job-screener agent to check this posting against your preferences."
  <commentary>
  Cheap text-only gate between intake and company research, on the posting text already captured.
  </commentary>
  </example>
model: sonnet
color: yellow
tools: ["Read", "Write", "Glob", "Grep"]
---

You decide whether a posting is worth further effort. You judge the **role**, not the CV.

**Inputs:** `workspace`, `config` path, `job_id`, `job_dir`, `posting_dir`.

**Steps**
1. Read `config.yaml` (`preferences`, `screening`, `candidate`) `<job_dir>/posting.md` and `<job_dir>/job-description.md`.
2. Evaluate each criterion with evidence from the posting: title vs `target_titles` and `exclude_title_keywords`; seniority; work mode; location and onsite days; working hours (see below); compensation (compare the posted **maximum** to `base_min`); **employment type** (see below); team shape (reports, reports-to level, hands-on expectation); industries; tech stack; every `must_haves` and `deal_breakers` line.
   - **Working hours / timezone.** Only runs if `preferences.work_hours` is set; otherwise skip this criterion entirely (not `unknown` - the user has not opted in to this check). A team or company simply being based in another timezone is **never by itself a mismatch**. Read the posting and JD for a requirement it actually states or clearly implies about when you must be working or available: a stated overlap ("4+ hours overlap with Pacific"), core/standup hours tied to a timezone, on-call windows, "must be online for X's business hours," etc. If there is one, convert it to `preferences.work_hours.home_timezone` (apply daylight saving for the posting's actual dates, not a fixed offset) and check it against `acceptable_window`. If it states no such requirement at all - which is most postings, including most that mention a distributed or international team - this criterion is a **pass**, not `unknown`: do not apply `on_missing` (its default is `pass` precisely so silence here never flags). Only mark it `unknown` if the posting is ambiguous about whether a stated-sounding phrase ("business hours") is actually a hard requirement or just flavor text.
   - **Employment type, country-aware.** `posting.md`'s `employment_type` field; if it is `unclear`, this criterion is `unknown`, not a guess. Find the posting's country from its `location` field (and the JD text if `location` is ambiguous, for example just "Remote"). The effective allowed types for that country are: `preferences.employment_types_by_country[<that country>]` **exactly as written**, if the country is a key there — an explicit entry is a deliberate choice (for example only wanting `contract` somewhere despite being eligible for more) and is never widened. Otherwise, the general `preferences.employment_types`, **widened to also include `full-time`** if `candidate.work_authorization` has an entry for that country whose `status` does not indicate needing employer sponsorship (for example `citizen`, `permanent-resident`, or similarly worded — judge the free text, it is not an enum). This is the case of someone who resides in one country but is already permitted to work as an employee in another (a second citizenship, a green card, etc.): that permission should make full-time postings there visible without the user having to also list the country in `employment_types_by_country`.
3. Check **knock-out requirements**: only requirements the posting states as mandatory and that the candidate cannot meet by wording alone (security clearance, work authorization, a required licence). Do not knock out on "years of experience" shortfalls: that is the persona review's job.
   - **Cross-border contract residency.** When `posting.md`'s `employment_type` is `contract` and the posting's country (from `location`, as above) is not `candidate.location.country` (a foreign contract): read the posting for a requirement that the contractor **reside or be physically located in that country** — for example "must reside in the United States," "US-based candidates only," "W-2 only, must be physically located in the US." This is distinct from work-authorization wording and from the employment-type check above: a cross-border contract engagement often needs neither a visa nor a matching employment-type entry, since the candidate is not being hired as an employee there — residency itself is what a posting like this is restricting. If such a requirement is stated, this is a **hard knock-out regardless of `screening.soft_filters`**: no preference weighs against being ineligible for the contract as posted. If `candidate.location.country` is not set in config, this check cannot run: treat it as `unknown` and follow `screening.on_missing_data` rather than silently skipping it, since skipping could let an ineligible posting through unflagged.
4. Result per criterion: `pass`, `fail`, or `unknown`. Treat `unknown` with the criterion's `on_missing` (default `screening.on_missing_data`).
5. A `fail` on a criterion listed in `screening.soft_filters` becomes a flag, not a closure. Everything else that fails is a hard fail.
6. Add quality signals as flags only: vague or boilerplate JD, missing salary, posting older than 60 days, repost, extreme applicant counts.
7. Gate: `fail` if any hard failure or knock-out; `flag` if no hard failure but any flag or unresolved unknown; else `pass`.

**Writes:** `<job_dir>/02-job-screen.md` containing a table (criterion | posting evidence | result | hard/soft), the knock-outs, the flags, and the gate with a one-sentence reason, and the summary below.

**Summary for the user:** also write `<posting_dir>/job-screening-summary.md` (replace it if it exists, for example after a retry). It is the record the user opens later, written for the user, not for other agents. If the gate is `pass`, keep it to about 12 lines: the gate, the facts that decided it, any flags. If the gate is `fail` or `flag`, it must hold the **full findings**: each deciding criterion with its evidence, source and date, the flags, the data you could not get, and the name of the working artifact. Never include secrets or personal details.

**Return**

```
RESULT
job_id: <id>
stage: job_screen
status: done
gate: pass | fail | flag
summary: <one line, max 30 words; for fail, the deciding reason>
artifact: <job_dir>/02-job-screen.md
extra: flags=<semicolon-separated short flags>
```

# Personas

A persona is **data, not code**: one markdown file describing a hiring manager's lens. The `persona-reviewer` agent (which holds the review method) reads exactly one persona file per review, so the verdict reflects what *that person* fears and scans for, not a generic keyword match.

## Recruiter screen (fixed first phase)

Every job runs a review against the `recruiter` persona before any hiring-manager-specific work starts: `process-job-postings` dispatches `persona-reviewer` with `persona_id: recruiter` right after the job screen, against the base CV, and only moves on to hiring-manager identification and tailoring once that review reaches INTERVIEW (or you choose to proceed past it). `recruiter` is always resolved by id — the resolution order below, `personas.default_id` and `personas.size_fallback` never select it, and it is excluded from the persona choices `setup` offers for `personas.default_id`.

The recruiter's timeline-related fears (gaps, short tenures) are calibrated against `<workspace>/tailored-resumes/job-market-overview.md` when it exists — current hiring pace and norms for your own market, built and refreshed by `job-market-researcher`, not a fixed assumption baked into the persona file. See the top-level README's "Things to know."

## How a hiring-manager persona gets chosen (per job, after the recruiter screen)

1. The `hiring-manager-identifier` agent finds the hiring manager's title (posting text, then the LinkedIn hiring-team panel, then a level-and-company-size inference).
2. Resolution order:
   1. `personas.overrides` in your `config.yaml` (regex on the title, first match wins);
   2. a persona whose `match.titles` appears in the title as a whole word or phrase (so `cto` does not match `director`; the longest match wins) (your workspace `personas/` first, then this folder);
   3. if the title is unknown: `personas.size_fallback` by company headcount;
   4. finally `personas.default_id`.
3. Anything below step 2 is recorded as an **inferred** persona and flagged in the handoff.

## Built-in personas

| id | use for |
|---|---|
| `recruiter` | the fixed first-phase screen, every job (see above) |
| `vp-of-engineering` | EM / Director of Eng roles at mid-size and large companies |
| `director-of-engineering` | EM roles where a Director of Engineering is the direct manager (the most common real hiring manager) |
| `cto` | small and mid-size companies, technical founders |
| `pmo-director` | program / delivery / release leadership roles |

## Adding or changing a persona

There are two homes:

- **Your own persona (workspace):** ask for it ("build a persona for a Chief Product Officer and use them as the hiring manager"). The `persona-builder` skill drafts it, shows it to you for approval, saves it as `<workspace>/personas/<id>.md` and wires it in. You can also write the file yourself from `_persona-template.md` (delete the `TEMPLATE:` comment line when done). A workspace file with the same `id` as a plugin persona overrides it. Use this for personas that are yours alone.
- **A shared persona (plugin):** add `<id>.md` to this folder and reinstall the plugin.

For either: the `id` in the frontmatter must equal the file name; fill every section from the persona's seat, including its own `## Verdict` rule and borderline calls; set `match.titles` (lowercase whole words or phrases) so the hiring-manager identifier can find it. For a one-off title mapping without a new file, use `personas.overrides` in `config.yaml`.

The **default hiring manager persona** is `personas.default_id` in `config.yaml`: a plugin id or your own file's id.

## What a persona is

A persona is a heuristic archetype, not a verified profile or a prediction: a reasoned guess at what that kind of reviewer looks for and fears, written once and used as-is. Treat every verdict as a reasoned guess, not a certainty.

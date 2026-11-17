# Personas

A persona is **data, not code**: one markdown file describing a hiring manager's lens. The `persona-reviewer` agent (which holds the review method) reads exactly one persona file per review, so the verdict reflects what *that person* fears and scans for, not a generic keyword match.

## How a persona gets chosen (per job)

1. The `hiring-manager-identifier` agent finds the hiring manager's title (posting text, then the LinkedIn hiring-team panel, then a level-and-company-size inference).
2. Resolution order:
   1. `personas.overrides` in your `config.yaml` (regex on the title, first match wins);
   2. a persona whose `match.titles` appears in the title as a whole word or phrase (so `cto` does not match `director`; the longest match wins) (your workspace `personas/` first, then this folder);
   3. if the title is unknown: `personas.size_fallback` by company headcount;
   4. finally `personas.default_id`.
3. Anything below step 2 is recorded as an **inferred** persona and flagged in the handoff.

## Built-in personas

| id | status | use for |
|---|---|---|
| `vp-of-engineering` | calibrated (from your original skill) | EM / Director of Eng roles at mid-size and large companies |
| `director-of-engineering` | draft | EM roles where a Director of Engineering is the direct manager (the most common real hiring manager) |
| `cto` | draft | small and mid-size companies, technical founders |
| `pmo-director` | draft | program / delivery / release leadership roles |

Likely gap worth adding next: `recruiter-screen` (the first human gate, which reads for keywords, level fit and risk, not depth). All three drafts need calibrating against real feedback.

## Adding or changing a persona

There are two homes:

- **Your own persona (workspace):** the `setup` skill creates `<workspace>/personas/<id>.md` from `_persona-template.md` when you choose "I'll define my own persona". You complete it and delete the `TEMPLATE:` comment line. A workspace file with the same `id` as a plugin persona overrides it. Use this for personas that are yours alone.
- **A shared persona (plugin):** add `<id>.md` to this folder and reinstall the plugin.

For either: the `id` in the frontmatter must equal the file name; fill every section from the persona's seat; set `match.titles` (lowercase whole words or phrases) so the hiring-manager identifier can find it. For a one-off title mapping without a new file, use `personas.overrides` in `config.yaml`.

The **default hiring manager persona** is `personas.default_id` in `config.yaml`: a plugin id or your own file's id.

## Keeping personas honest

A persona is an informed archetype, not a prediction. Its INTERVIEW verdict is only as good as its calibration. After every real recruiter message, screen or interview, add one line to the persona's `Calibration log` and adjust the sections it contradicts. Mark a persona `calibrated` only once it has been checked against real feedback.

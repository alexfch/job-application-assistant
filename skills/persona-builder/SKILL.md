---
name: persona-builder
description: "Builds or edits a reviewer persona for any position (a hiring manager such as Chief Product Officer, Head of QA or Director of Platform, or the recruiter), shows it to the user for approval, saves it in the workspace personas/ folder and puts it to work in the tailoring process in the role the user wants. Use when the user says 'build a persona for ...', 'the hiring manager for the position I'm looking for is a ...', 'there is no persona for ...', 'use a ... as the hiring manager', 'add a reviewer persona', 'change the CTO persona', 'make the recruiter stricter about ...', or when a run reported a persona_gap and the user wants it filled."
---

# Persona builder

A persona is one markdown file describing how one kind of reviewer reads a CV: what they are betting on, what they fear, what they scan for and where their line between INTERVIEW and PASS is. You draft it, the user corrects it, and you wire it into the pipeline. Talk in plain language; show file paths, frontmatter or config keys only if asked.

## 1. Locate things

- **Workspace:** the folder holding `config.yaml`. If there is none, run the `setup` skill first.
- **Plugin root:** `${CLAUDE_PLUGIN_ROOT}`; if the variable is not expanded, locate `personas/_persona-template.md` with Glob.
- Read `<plugin>/personas/_persona-template.md` (the required shape), the frontmatter of every persona in `<plugin>/personas/` and `<workspace>/personas/` (what already exists), and the `personas` block of `config.yaml` (what is already wired).

## 2. Settle who it is and what it is for

Take both from what the user already said, and ask only for what is missing.

1. **Position.** Any title, in the user's words. If an existing persona already covers it (same title or a close variant in `match.titles`), say so and ask whether to use that one, adjust it, or build a separate one.
2. **Role in the tailoring process.** One or more of:

   | What the user wants | How it is wired (step 5) |
   |---|---|
   | Hiring manager whenever a posting's manager has this title | `match.titles` in the persona file; nothing else |
   | Hiring manager when the manager cannot be identified | `personas.default_id` |
   | Hiring manager for every job | `personas.overrides` with `title_regex: ".*"`, as the last entry |
   | Hiring manager for jobs whose manager's title looks like X, where X is a different position than the persona's own | an entry in `personas.overrides` |
   | Hiring manager for companies of a certain size, when the title is unknown | `personas.size_fallback` |
   | Hiring manager for one particular posting | no config change; a per-job choice |
   | The recruiter who screens the CV first | the file is `<workspace>/personas/recruiter.md`, which replaces the built-in recruiter |
   | Only an opinion on a CV, on request | no wiring |

   "For the position I'm looking for the hiring manager is a ..." without further detail means the first row, and usually the second as well: titles are often not stated in a posting, so ask whether it should also be the fallback.

   The pipeline has two review phases, recruiter then hiring manager. If the user wants an additional automatic review by a third person, say that this is not supported yet and offer the closest option (usually an on-request review).

## 3. Draft

Write the persona from that person's seat, following every section of `_persona-template.md`. Use a built-in persona such as `director-of-engineering.md` as the reference for depth and length. Ground it in:

- what the user told you about this person or position, which beats everything else;
- the candidate's own target titles and background from `config.yaml` (they decide which conditional fears are worth writing);
- job descriptions already saved under `<workspace>/tailored-resumes/*/*/job-description.md` that fit this position, if there are any (read a few, not all);
- general knowledge of the role. Search the web only if the position is unfamiliar.

Rules:

- `id`: kebab-case, equal to the file name without `.md`. Reuse a built-in id only when the user wants to replace that built-in persona.
- `match.titles`: lowercase, the title and its common spellings. They are matched as whole words or phrases and the longest match wins, so avoid short generic entries (`manager`, `director`) that would capture other personas' postings.
- The `## Verdict` section needs a real decision rule and at least two borderline calls. A persona that never says PASS is useless.
- Describe a kind of reviewer, never a named real person.
- Write nothing about the candidate's own achievements: the persona judges a CV, it is not a source of facts for one.
- No `TEMPLATE:` line and no placeholder text in the result: the pipeline refuses a file that contains the marker.

## 4. Get approval

Show the user a short version in chat: who this person is and the question they ask of every CV, their fears as one line each, the must-haves, and where the INTERVIEW / PASS line is. Ask whether to save it or what to change. Iterate until they approve. **Do not save or wire anything before they do.**

## 5. Save and wire

1. Write `<workspace>/personas/<id>.md` (create the folder if needed). When editing a built-in persona, copy it there and edit the copy; never change files in the plugin.
2. Apply the wiring chosen in step 2, changing only the keys it needs in `config.yaml`:
   - `personas.overrides` is checked before title matching, first match wins. A `".*"` entry therefore goes last, and tell the user that while it is there no other persona will be picked as hiring manager.
   - If an existing override or a longer `match.titles` entry of another persona would win over this one for the titles the user cares about, say so and offer the fix.
   - For one posting: if that job is in a run now, follow "A persona the user picks for a posting" in the `process-job-postings` skill. Otherwise there is nothing to store: tell the user to name the persona when they send the link.
   - `recruiter` is never a value of `default_id`, `overrides` or `size_fallback`.
3. If `config.yaml` changed, run `python3 <plugin>/scripts/validate_config.py <workspace>/config.yaml` and fix anything until it prints `config OK`.

## 6. Confirm

Two or three lines: the persona's name, when it will be used from now on, and how to change it. Jobs already reviewed keep their verdicts; offer to re-review one with the new persona only if the user mentioned a specific job.

---
id: replace-with-kebab-case-id          # must equal the file name without .md
display_name: Human-readable title
match:
  titles: ["title as it appears on LinkedIn", "common variant"]   # lowercase; matched as whole words or phrases against the hiring manager title
  hires_roles: ["roles this persona typically hires"]
  typical_company_size: { min: 50, max: 500 }                     # used only for inference when the title is unknown
default_disc: { primary: D, secondary: C }                        # DISC lens used when the JD analysis gives no confident read
conditional_fears:                                                # optional; apply only when the condition matches the candidate config
  - when: "candidate.background.current_function in [qa, release-management]"
    applies: "adjacent-function"
---

# Persona: <display name>

<!-- TEMPLATE: delete this line once every section below is filled in. The pipeline refuses to use a persona file that still contains it. -->

One paragraph: what this person needs the hire to take off their plate, what they
personally answer for upward that a bad hire would cost them, and the single question
they ask of every CV. End with that question, in the form "would this CV make me feel
safer or more nervous about <what they are betting>?"

## Default fears
Used as the fear list when the JD analysis supplies none; background context when it does.
- Fear name: one sentence on what goes wrong.
- ...
- [conditional: adjacent-function] Fear that applies only to function-switchers.
- If any fear here is about timeline (gaps, tenure length, how long a search "should" take), say so and point at `<workspace>/tailored-resumes/job-market-overview.md`: `persona-reviewer` reads it when present and applies its current-conditions calibration instead of a fixed number. Don't hardcode a specific threshold here if the file can supply one; state the sensible fallback to use only when the file does not exist yet.

## What they scan a CV for
- Must-have, fast disqualifiers if missing or vague
- Optional / flexible

## Red flags
Phrases, patterns, or gaps that make this person stop reading.

## Verdict

INTERVIEW once the major concerns (the supplied fears, otherwise the default ones) are addressed on the CV. Otherwise PASS.

- State the rule that decides whether a concern counts as addressed (for example: only a decision or outcome the candidate personally drove, with a number or a named result; a title or a skills list alone does not address anything).
- State which missing or vague must-haves from the scan list are, by themselves, a PASS.
- Say what may stay thin (probed live in the call) versus what cannot be missing at all.

Borderline calls:
- One or two concrete "CV shows X but not Y -> INTERVIEW; CV shows neither -> PASS" examples, so the reviewer has a real line to judge against instead of guessing.

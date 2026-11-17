---
id: replace-with-kebab-case-id          # must equal the file name without .md
display_name: Human-readable title
status: draft                           # draft | calibrated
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

One paragraph: the single question this person asks of every CV. Use the form
"would this CV make me feel safer or more nervous about <what they are betting>?"

## What they need the hire to solve
Concrete problems this person wants off their plate. Written from their seat, in their words.

## Their own responsibilities the hire influences
What they answer for upward (roadmap, budget, delivery, quality, risk). What a bad hire costs THEM personally.

## Default fears
Used as the fear list when the JD analysis supplies none; background context when it does.
- Fear name: one sentence on what goes wrong.
- ...
- [conditional: adjacent-function] Fear that applies only to function-switchers.

## What the ideal hire looks like
Evidence this person trusts. Prefer observable proof (outcomes, scope in numbers) over traits.

## What they scan a CV for
- Must-have, fast disqualifiers if missing or vague
- Optional / flexible

## Red flags
Phrases, patterns, or gaps that make this person stop reading.


## Calibration log
Append real-world evidence here so the persona gets sharper over time.
- YYYY-MM-DD | company/role | what actually happened (recruiter feedback, interview question, outcome) | what to change in this file

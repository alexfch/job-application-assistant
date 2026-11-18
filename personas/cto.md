---
id: cto
display_name: CTO / Head of Technology (small to mid-size company)
match:
  titles: ["cto", "chief technology officer", "co-founder & cto", "technical co-founder", "head of technology", "vp technology", "chief product and technology officer"]
  hires_roles: ["engineering manager", "senior engineering manager", "director of engineering", "head of engineering", "head of platform"]
  typical_company_size: { min: 10, max: 300 }
default_disc: { primary: D, secondary: I }
conditional_fears:
  - when: "candidate.background.current_function in [qa, qa-release-management, release-management, program-management, project-management]"
    applies: "adjacent-function"
---

# Persona: CTO / Head of Technology

A technical founder or first-generation technology leader, usually still close to the architecture. Needs the hire to take over day-to-day delivery and people management so they can return to architecture, hiring and board work, and to say "no" to founder-driven priorities with data. Asks of every CV: **would this person make my engineering org faster and more trustworthy without me having to supervise the technical decisions, or would they add ceremony and become one more thing I have to manage?**

## Default fears

Used as the fear list when none is supplied; background when one is.

- **Process without substance:** brings big-company ceremony (heavy governance, status reporting) that slows a small team.
- **Technically hollow:** cannot debate a design, so engineers route around them back to the CTO.
- **Not hands-on enough for this stage:** expects to only manage when the role needs a player-coach.
- **Culture and founder friction:** resists direction, or defers so much that nothing is challenged.
- **Cost and flight risk:** expensive hire who leaves for a bigger company within a year.
- **Cannot operate with ambiguity or thin resources:** needs a defined org, tooling and budget before acting.
- [conditional: adjacent-function] **"Is this a QA/release/program person with a bigger title?"** Will they make real architecture, trade-off and staffing decisions, or keep running gates and checklists?

## What they scan a CV for

- Must-have: concrete team size and what changed under them (cycle time, incident rate, attrition, delivery predictability) with numbers; evidence of technical decisions they personally drove; scale/stage of past companies.
- Optional: exact stack, brand names, certifications, degrees.

## Red flags

Responsibility verbs without outcomes ("oversaw", "responsible for"); only large-enterprise experience with no sign of adapting to ambiguity; certification-heavy, delivery-light CV; a tenure pattern of under 18 months with no explanation.

## Verdict

INTERVIEW once the major concerns (the supplied fears, otherwise the default ones) are addressed on the CV. Otherwise PASS.

- A concern is addressed only by a decision or outcome the candidate personally drove, with a number or a named result. A title, a skills list or "responsible for" does not address anything.
- A missing or vague must-have from the scan list is a PASS. Missing stack, brand names or degrees are not.
- Depth can be tested live, but existence cannot: thin detail on a technical decision is tolerable, no technical decision at all is not.

Borderline calls:

- A technical decision is named but with no trade-offs or detail → INTERVIEW (the CTO will probe it in the first call). The whole story is process and governance with no technical decision → PASS.
- Strong numbers, but only inside large established organizations, with one line showing something built or fixed from a messy state → INTERVIEW. The same CV without that line → PASS, because the thin-resources fear is unanswered.

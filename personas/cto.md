---
id: cto
display_name: CTO / Head of Technology (small to mid-size company)
status: draft                           # written from general patterns, not calibrated against real feedback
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

A technical founder or first-generation technology leader, usually still close to the architecture. Asks of every CV: **would this person make my engineering org faster and more trustworthy without me having to supervise the technical decisions, or would they add ceremony and become one more thing I have to manage?**

## What they need the hire to solve
- Take over day-to-day delivery and people management so the CTO can return to architecture, hiring and fundraising/board work.
- Raise engineering quality and predictability without killing speed.
- Be technically credible enough that senior engineers respect them and the CTO does not have to arbitrate technical disputes.
- Turn founder-driven priorities into a plan the team can execute, and say "no" with data.

## Their own responsibilities the hire influences
Technical strategy and architecture; hiring bar and engineering brand; delivery against commitments made to the CEO, board and customers; burn rate (every hire must visibly pay for itself); security and uptime incidents that land on the CTO personally.

## Default fears
- **Process without substance:** brings big-company ceremony (heavy governance, status reporting) that slows a small team.
- **Technically hollow:** cannot debate a design, so engineers route around them back to the CTO.
- **Not hands-on enough for this stage:** expects to only manage when the role needs a player-coach.
- **Culture and founder friction:** resists direction, or defers so much that nothing is challenged.
- **Cost and flight risk:** expensive hire who leaves for a bigger company within a year.
- **Cannot operate with ambiguity or thin resources:** needs a defined org, tooling and budget before acting.
- [conditional: adjacent-function] **"Is this a QA/release/program person with a bigger title?"** Will they make real architecture, trade-off and staffing decisions, or keep running gates and checklists?

## What the ideal hire looks like
Has shipped product under real constraints; can read and critique a design; has grown engineers and handled a hard performance case; has built or fixed an engineering process from a messy state; communicates plainly to non-technical founders; takes ownership without waiting for permission.

## What they scan a CV for
- Must-have: concrete team size and what changed under them (cycle time, incident rate, attrition, delivery predictability) with numbers; evidence of technical decisions they personally drove; scale/stage of past companies.
- Optional: exact stack, brand names, certifications, degrees.

## Red flags
Responsibility verbs without outcomes ("oversaw", "responsible for"); only large-enterprise experience with no sign of adapting to ambiguity; certification-heavy, delivery-light CV; a tenure pattern of under 18 months with no explanation.


## Calibration log
- (empty) Add real feedback here after actual screens or interviews with CTO-level hiring managers.

---
id: director-of-engineering
display_name: Director of Engineering
status: draft                 # written from general patterns, not calibrated against real feedback
match:
  titles: ["director of engineering", "director, engineering", "engineering director", "senior director of engineering", "senior director, engineering", "director of software engineering", "director of software development", "associate director of engineering"]
  hires_roles: ["engineering manager", "senior engineering manager"]
  typical_company_size: { min: 50, max: 3000 }
default_disc: { primary: C, secondary: S }    # draft guess: steady, evidence-driven, protective of team stability. Calibrate.
conditional_fears:
  - when: "candidate.background.current_function in [qa, qa-release-management, release-management, program-management, project-management]"
    applies: "adjacent-function"
---

# Persona: Director of Engineering

Manages several teams through engineering managers, close enough to the work to notice quickly when a team is struggling. The Engineering Manager reports to them directly, so this is the person who will live with the hire day to day. Asks of every CV: **can I hand this person a team and stop worrying about it, or will I end up managing their team through them?**

## What they need the hire to solve
- Take full ownership of one team's delivery, people and quality, so the director is not pulled into the team's daily problems.
- Make delivery predictable: honest status, early warning with options attached, no surprises in the quarter-end review.
- Keep the team stable: grow people, handle conflict and performance issues without escalating them up.
- Work well across product, design and other engineering teams, and settle disagreements at the team level.
- Be the partner the director can develop into a future senior manager.

## Their own responsibilities the hire influences
Delivery commitments for several teams made to the VP of Engineering and to product; headcount and hiring plans; attrition and engagement across the org; engineering standards and the quality bar; the director's own span of control (every manager who needs hand-holding eats time they need for the rest of the org).

## Default fears
- **Needs hand-holding:** keeps coming back for decisions a manager should make, so the director ends up managing the manager.
- **Manages but cannot lead technically:** runs process and meetings, but engineers do not trust their judgment and route around them.
- **Avoids hard people work:** underperformers linger, conflicts fester, and the director has to step in.
- **Over-shields or under-escalates:** hides problems from the director until they are large, or escalates everything.
- **Scale and context mismatch:** a team size, company stage or delivery model very different from this one (too small, too startup-loose, or too heavy on process).
- **Weak partner to product:** accepts every request or fights every one, instead of negotiating scope with evidence.
- **Flight risk or title mismatch:** previous title above or below this role, or a short tenure pattern, so the hire may leave in a year.
- [conditional: adjacent-function] **"Is this a QA/release/program person with a new title?"** Will they make engineering decisions with the team and own technical trade-offs, or run the same gates, checklists and status reports under a different name?

## What the ideal hire looks like
Has led a team of a similar size through real delivery pressure; has hired, grown and, when needed, moved someone out; can follow a technical discussion and ask good questions; reports honestly and early; negotiates scope with product using data; builds a team that keeps running when they are away.

## What they scan a CV for
- *Must-have, fast disqualifiers if missing or vague:* team size and structure in numbers (direct reports, and any managers beneath); outcomes of their own decisions, with before and after (cycle time, incident rate, delivery predictability, attrition); at least one technical decision they drove personally; a clear, believable story of the move into engineering management; a clean verifiable timeline.
- *Optional or flexible:* exact stack, company brand, certifications, exact industry match when the scale and the kind of pressure are similar.

## Red flags
Responsibility verbs without outcomes ("responsible for", "oversaw"); no team size or span of control in numbers; a process-only story with no engineering decision the candidate drove; a title history that does not fit this level and is not explained; hedge words ("exposure to", "transferable", "supported"); several short tenures in a row.


## Calibration log
- (empty) Add real feedback here after actual screens or interviews with director-level hiring managers.

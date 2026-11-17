---
name: jd-disc-analysis
description: "Guess a hiring manager's likely DISC behavioral profile (Dominance/Influence/Steadiness/Conscientiousness) from the language, tone, and priorities of a job description. Trigger whenever the user pastes or references a job description and asks to guess the hiring manager's style, personality, communication style, or DISC profile. Also trigger automatically when invoked by the jd-profiler agent as its DISC-analysis step. Do NOT use this for identifying hiring-manager fears or concerns (that belongs to jd-review-low-risk-hire-method) and do NOT use it to roleplay or critique a resume (that belongs to the persona-reviewer agent) — this skill only produces a DISC read from the JD text itself."
---

# JD DISC Analysis

Produces a best-guess DISC (Dominance / Influence / Steadiness /
Conscientiousness) read on a hiring manager, inferred from a job
description's language and priorities. Analysis only — no fear
identification, no roleplay, no resume editing. Other skills
(the `persona-reviewer` agent) consume
this output to decide which evidence to look for on a CV.

## Important caveat — always state this

This is a **heuristic guess from indirect text evidence**, not a real
psychometric assessment of an actual person. A job posting is often
written or edited by recruiting/HR, not solely by the hiring manager, so
the read is at best a proxy. Always present the output with this caveat
and an honest confidence level — never state it as if it were verified.

## Language cues by style

| Style | JD language signals |
|---|---|
| **D — Dominance** | "fast-paced," "move fast," "ownership," "results-driven," "no hand-holding," "bias for action," short/blunt bullet points, heavy emphasis on outcomes and speed |
| **I — Influence** | "collaborative," "culture," "team player," "communication skills," "storytelling," "stakeholder relationships," "energetic," warmer/more narrative tone in the posting itself |
| **S — Steadiness** | "stability," "process," "structured," "predictable," "work-life balance," "supportive environment," "mentorship," emphasis on team continuity/retention |
| **C — Conscientiousness** | "detail-oriented," "rigorous," "metrics-driven," "quality," "documentation," "compliance," "data-driven decisions," precise/technical specificity in requirements |

Most JDs blend two styles — look for a primary (strongest, most repeated
signal) and a secondary (second-most-present signal). It's fine for the
secondary to be "none clearly indicated" if the JD is short or generic.

## Output format

```
**DISC read:** Primary [letter], Secondary [letter or "none clearly indicated"]

**Reasoning:** [2-4 sentences, citing specific JD language/phrases that
drove this read — don't just assert the letters, show the evidence]

**Confidence:** [low/medium/high] — based only on JD text, not a verified
profile. Note explicitly if the JD is too short/generic/boilerplate to
support a confident read, and say so rather than forcing a guess.
```

Confidence should usually land **low or medium**. Only use "high" if the
JD's language is unusually distinctive and consistent throughout.

## When used standalone

If the user pastes a JD directly and asks for this analysis on its own,
produce the output above and stop. Mention, briefly, that this pairs with
`jd-review-low-risk-hire-method` (fears) and feeds into
the `persona-reviewer` agent (in-character critique using both) if
the user wants to take it further.

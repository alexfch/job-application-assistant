---
name: jd-review-low-risk-hire-method
description: "Analyze a job description to extract the hiring manager's likely fears, using the Lowest-Risk Hire / Fear-Map method. Trigger whenever the user pastes or references a job description and asks to identify hiring-manager fears, run a 'fear map', or analyze what a JD is really asking for/worried about. Also trigger automatically when invoked by the jd-profiler agent as its fear-analysis step. Do NOT use this for guessing the hiring manager's DISC/behavioral style (that belongs to jd-disc-analysis), for writing or editing a resume/CV directly (that belongs to the cv-tailor agent), or for critiquing a resume in-character (that belongs to the persona-reviewer agent) — this skill only analyzes the job description itself for fears and outputs structured findings."
---

# JD Review: Lowest-Risk Hire Method

Analyzes a job description and outputs the hiring manager's likely fears
(Fear-Map). This skill produces fear analysis only — it does not read DISC
style (see `jd-disc-analysis` for that), does not touch a resume, and does
not roleplay. Other skills and agents (the `jd-profiler` and
`persona-reviewer` agents) consume its output.

## The underlying idea

At the director/VP level, the hiring manager isn't asking "who is most
impressive?" — they're asking "who is least likely to be a bad hire?" Their
real driver is fear. Everything in a job posting — what's emphasized,
what's repeated, what's vaguely worded, what's conspicuously absent — is a
trace of what the hiring manager is afraid of getting wrong. This skill
reverse-engineers those fears from the text.

## Step 1: Name the fears

Read the JD closely and produce **3-5 fears**, ranked by how strongly the
JD signals them. For each fear, use signal patterns like these:

- **Repeated or front-loaded requirements** → often the fear that already
  burned them once (e.g. a repeated emphasis on "experience managing
  through ambiguity/reorg" often means they just lived through a messy one).
- **Vague or hedged language around a specific area** ("some familiarity
  with," "exposure to") → either a genuinely lower bar, or a fear they
  can't yet articulate precisely — flag it as uncertain either way.
- **Requirements stated with no explanation** (e.g. "strong stakeholder
  management" with zero context) → often signals a known internal friction
  point: competing priorities, a difficult exec, cross-team politics.
- **Seniority/scope mismatch** between the role and the team size, budget,
  or blast radius described → signals fear about operating at scale without
  hand-holding.
- **Company-stage and context clues** (startup vs. enterprise, regulated
  vs. not, recent layoffs/funding signals, "fast-paced" vs. "process-
  driven") → shape fear *type*: stability, speed, compliance, cost
  discipline.
- **What's missing** — if a JD for a senior technical leadership role never
  mentions technical depth, that itself is a signal (maybe they're already
  worried about the opposite: someone too far from the code).

Default fear to check for, unless the JD clearly rules it out: for any
engineering-manager-and-above posting, consider whether the JD signals worry
about candidates who can talk process but not make real technical/product
calls — this is a very common hidden fear behind EM postings, especially
ones heavy on "cross-functional" and "process" language without technical
specifics.

Output each fear as:

```
- **[Short fear name]** — [1-2 sentence read of what they're worried about]
  Signal: "[short quote or close paraphrase from the JD]"
```

## Output format

Always output in this order so downstream skills can parse it reliably:

```
## JD Fear-Map: [role title] at [company/context if known]

**Fears (ranked):**
1. ...
2. ...
(3-5 total)

**High-risk reads this JD would likely penalize:** [note if the JD's
tone suggests they'd specifically dislike the Agnostic / Spray-and-Pray'er
/ Generalist resume patterns — most JDs implicitly penalize all three, but
call out anything unusually explicit]
```

## When used standalone (not via the orchestrator)

If the user pastes a JD directly and asks for this analysis on its own,
produce the output above and stop — don't proceed to resume critique or
DISC analysis unless asked. Offer, briefly, that this pairs with
`jd-disc-analysis` (style read) and feeds into the
`persona-reviewer` agent if they want both applied
to an actual resume review next.

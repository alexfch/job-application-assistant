# Experience collection
<!-- schema: 2 -->

The verified facts about your experience that the CV tailor may use, together with your base CV. If a fact is not here or in your base CV, it will not appear on a tailored CV.

**Who writes it:** you, and the **experience builder** (say "build my experience collection"), which reads your documents, interviews you and adds an entry only after you approve it. Nothing else in the plugin writes this file. Facts you give in chat during a tailoring run are saved in that posting's `user-answers.md`, with ready-to-paste entries. A "no evidence for this" answer is not recorded here — it goes to `absent-experience.md` instead, so later jobs don't ask the same thing twice.

**How to read it:** fact fields (`scope`, `situation`, `action`, `result`) are plain facts. `relevance` lines say why a fact matters for each target role. `confidence` says how a fact may be used: `approximate` numbers must be written as approximate. Never claim anything listed under Confirmed gaps.

The full format is in the plugin (`skills/experience-builder/references/entry-format.md`). Check the file with `python3 <plugin>/scripts/validate_experience.py experience-collection.md`.

Example entry (in a code block, so it is ignored):

```
### EXP-000 · Example Corp · Director, Release Management · 2019-03 to 2024-06
- status: active
- added: 2026-01-01 · updated: 2026-01-01
- type: accomplishment
- role: ROLE-00
- tags: [people-management, delivery]
- competencies: [EM-DEL-02, EM-PPL-04]
- scope: 9 direct reports across 3 time zones; 40 engineers in the release train
- situation: Releases slipped one week in four and rollbacks were frequent.
- action: Replaced the manual sign-off with an automated gate, coached two leads to own it, and ran the weekly release review myself.
- result: Rollbacks fell from 12 to 3 per quarter; on-time releases rose from 74% to 93%.
- evidence: SRC-004 (slide 7); INT-003-02
- confidence: documented
- relevance:
  - engineering-manager: Predictable multi-team delivery through a change the user drove, and two leads grown into ownership.
```

## Prompts to get you started

If you are filling this in yourself rather than through the experience builder, and are moving into engineering management, hiring managers worry most about what is missing. Try to write at least one entry for each:

1. The largest team you led or directly managed, and how many direct reports you had
2. People you hired, grew, promoted, or performance-managed
3. An outage, release failure, or crisis you ran from start to finish
4. A technical or product decision you drove or overruled, and why
5. A time you worked with unclear goals or too few resources
6. Budget or headcount you owned or influenced
7. A conflict across teams or levels that you resolved
8. A measurable change you caused (cycle time, defects, release frequency, cost)

## Target roles

- engineering-manager · Engineering Manager · added (date)

## Career timeline

## Skills inventory

| ID | Skill | Category | Depth | Last used | Evidence |
|---|---|---|---|---|---|

## Entries

## Confirmed gaps

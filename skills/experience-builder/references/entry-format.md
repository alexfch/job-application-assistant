# Experience collection format (schema 2)

`experience-evidence.md` is the only file the tailoring pipeline reads for facts beyond the base CV. It is designed for a CV tailor to scan fast and quote safely:

- every item has a stable ID the tailor can cite;
- facts and framing are kept apart: `situation`, `action`, `result` and `scope` are plain facts; `relevance` lines explain why they matter for each target role;
- every claim points to its evidence, and its confidence says how it may be used;
- what must never be claimed is written down too (Confirmed gaps).

The file is written by the experience builder's knowledge engineer, only from items the user approved, and by the user directly. Validate with `python3 <plugin>/scripts/validate_experience.py <workspace>/experience-collection/experience-evidence.md`.

## File layout (sections in this order)

```
# Experience collection
<!-- schema: 2 -->

<short header: who writes it, how to use it>

## Target roles
## Career timeline
## Skills inventory
## Entries
## Confirmed gaps
```

## Target roles

```
- engineering-manager · Engineering Manager / Senior Engineering Manager · added 2026-11-19
```

The key (`engineering-manager`) is what `relevance` lines use.

## Career timeline (one block per job, newest first)

```
### ROLE-01 · Acme Corp · Director, QA & Release Management · 2021-03 to 2024-06
- status: active
- company: B2B SaaS, payments; ~800 employees; Series D
- location: Toronto, hybrid
- reported to: VP of Engineering
- scope: 9 direct reports (3 QA leads, 6 engineers); 28 indirect; 4 locations; release train of 40 engineers
- budget: tooling and contractor budget CAD 450k/year (owned)
- products: payments platform, merchant mobile apps
- evidence: SRC-001; INT-001-03
```

Use `unknown` for a field the user does not know; never leave a guess.

## Skills inventory

```
| ID | Skill | Category | Depth | Last used | Evidence |
|---|---|---|---|---|---|
| SKL-001 | Release orchestration at scale | process | expert | 2024 | EXP-003, EXP-011 |
```

Category: `leadership`, `process`, `technical`, `tool`, `domain`, `language`. Depth: `working`, `strong`, `expert`, based on evidence, not self-rating alone.

## Entries

```
### EXP-012 · Acme Corp · Director, QA & Release Management · 2022-01 to 2022-09
- status: active
- added: 2026-11-21 · updated: 2026-11-21
- type: accomplishment
- role: ROLE-01
- tags: [delivery, process, cross-functional]
- competencies: [EM-DEL-02, EM-TEC-03]
- scope: 6 product teams, 40 engineers in the release train
- situation: Releases slipped one week in four and rollbacks were frequent.
- action: Replaced manual sign-off with an automated quality gate, coached two leads to own it, ran the weekly release review.
- result: Rollbacks fell from 12 to 3 per quarter; on-time releases rose from 74% to 93%.
- evidence: SRC-004 (slide 7); INT-003-02
- confidence: documented
- relevance:
  - engineering-manager: Predictable cross-team delivery and a measured process change the user drove; answers "can they run delivery for several teams?"
```

Fields:

| Field | Rule |
|---|---|
| `status` | `active` or `retired` (never delete an entry) |
| `type` | `accomplishment`, `responsibility`, `situation` (a hard situation handled), `recognition` (feedback, award, recommendation), `side-activity` (talks, posts, communities, education) |
| `role` | the `ROLE-##` it happened in, or `none` for side activities |
| `tags` | from: people-management, hiring, coaching, delivery, incident, technical-decision, ambiguity, budget, cross-functional, quality, process, strategy, org-design, stakeholder-management, communication, culture, customer, recognition |
| `competencies` | competency IDs from `experience-collection/engagement/competency-matrix.md` |
| `scope` | numbers and size only |
| `situation` | one or two sentences |
| `action` | what the user personally did; if the user contributed to a team result, say what part was theirs |
| `result` | what changed; numbers only when real; `not measured` is allowed |
| `evidence` | `SRC-###` (with location when known) and/or `INT-NNN-kk` |
| `confidence` | `documented` (a source shows it), `recalled` (the user's account), `approximate` (the user gave approximate numbers: the tailor must write them as approximate, marked the way the base CV marks approximate numbers, for example "~30%") |
| `relevance` | one line per active target role: why a hiring manager for that role would care. Framing lives here, not in the fact fields |
| `quote` | optional, `recognition` entries only: a short quote in English (translated when the original is not) with who said it |

## Confirmed gaps

```
### GAP-02 · EM-PPL-03 · Formal performance management of engineers
- target roles: engineering-manager
- confirmed: 2026-11-22 (INT-004-05)
- what is missing: Has never run a performance improvement plan or a dismissal.
- closest real evidence: EXP-017 (coached an underperforming QA lead back to good standing)
- do not claim: running PIPs, firing, formal performance processes
```

The tailor must never write or imply anything in a gap's `do not claim` line. A gap is recorded only after the user confirms it.

A `GAP-##` here is this engagement's own considered output, with its closest real evidence worked out by the team. It is distinct from `<workspace>/<cv.absent_experience_path>` (default `experience-collection/absent-experience.md`): a quick, per-job `ABS-###` confirmation `cv-tailor` records on its own when the user says they have no evidence for a tailoring concern. The knowledge engineer does not write that file, but a `GAP-##` drafted here should check it isn't just duplicating an existing `ABS-###` under another name.

## Compatibility

Schema 1 entries (the original template's `source`, `tags`, `scope`, `situation`, `action`, `result`, `status`) are still valid. The knowledge engineer upgrades them in place when it next touches them, keeping their `EXP` IDs.

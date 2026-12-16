# Seed competency matrix: Engineering Manager

The `xb-engineering-leader` agent starts from this seed, adapts it to the user's target profile (seniority, company size, industry, domain) and saves the result as `experience-collection/engagement/competency-matrix.md`. It is a synthesis of the competencies that commonly appear in published engineering-management career ladders and EM interview loops; it is not any single company's framework. For another target role, the leader writes a new section in the same shape.

Each competency has:
- **Strong evidence:** what convinces a sceptical hiring manager.
- **Fear it answers:** the worry it removes.
- **Where QA/RM evidence hides:** where a QA or Release Management leader usually has real evidence without calling it that. This is where to dig, never permission to relabel.
- **Priority:** `critical` (a missing one usually means no interview), `high`, `medium`.

## Role key: `engineering-manager`

### People leadership (PPL)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-PPL-01 | Management scope | Direct and indirect report counts, their roles and levels, locations, how long | "Managed 4, now needs 12" | QA and automation engineers, leads managing leads, contractors and vendors, matrixed release staff | critical |
| EM-PPL-02 | Hiring and team building | Roles hired, how many, the bar and process designed, built a team from scratch, retention of hires | "Can't build a team" | Built an automation team, defined QA hiring loops, interviewed for dev teams, converted contractors | critical |
| EM-PPL-03 | Performance management and hard conversations | A specific underperformance case handled end to end; feedback given; exits handled | "Avoids the uncomfortable people work" | Coaching a struggling QA lead, role changes, contractor terminations, calibration panels | critical |
| EM-PPL-04 | Coaching, growth and promotion | People promoted or grown into bigger roles, career plans, mentoring outcomes | "Won't grow people" | Manual testers grown into SDETs, leads grown from engineers, people who moved into dev roles | high |
| EM-PPL-05 | Team health, engagement, retention | Engagement or attrition numbers, a morale turnaround, burnout prevented | "Team will churn" | Release on-call load reduced, crunch eliminated, distributed-team rituals | medium |

### Delivery and execution (DEL)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-DEL-01 | Predictable delivery | Plans made and met, delivery metrics before and after | "Things will slip" | Release calendars, release-readiness criteria, go/no-go ownership | critical |
| EM-DEL-02 | Cross-team coordination | Several teams aligned on a delivery, dependencies resolved | "Can't operate beyond one team" | Release trains, multi-team release coordination, integration testing across teams | high |
| EM-DEL-03 | Prioritisation and trade-offs | A scope, quality or time trade-off the user decided and defended | "Can't say no / can't decide" | Ship or no-ship calls, risk-based test scope, defect triage authority | critical |
| EM-DEL-04 | Engineering metrics and improvement | DORA-style or cycle-time metrics introduced and improved | "No data-driven management" | Lead time, change failure rate, escaped defects, MTTR the user already tracked | high |

### Technical leadership (TEC)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-TEC-01 | Technical decisions personally driven | A technical decision with options, trade-offs and outcome | "Process person with no technical judgment" (the sharpest fear for adjacent functions) | Test architecture, framework choice, CI/CD design, branching strategy, build-vs-buy of tooling | critical |
| EM-TEC-02 | Quality, reliability and architecture influence | Changed how software is designed or built to improve quality or reliability | "Can't hold the technical bar" | Shift-left, testability requirements, contract testing, observability, release safety (flags, canaries) | high |
| EM-TEC-03 | Engineering practices and developer productivity | A practice or tool adopted by developers with a measured effect | "Won't improve how the team works" | CI pipelines, test automation adopted by devs, pre-merge gates, environment management | high |
| EM-TEC-04 | Technical credibility | Hands-on depth that engineers respect: code, scripts, reviews, design docs | "Engineers won't respect them" | Automation code, tooling written, design reviews joined, technical talks | high |

### Operational excellence (OPS)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-OPS-01 | Incident and crisis leadership | An outage, failed release or crisis led from start to finish, with the post-mortem changes | "Untested under pressure" | Rollbacks, hotfix releases, release-day incidents, production defect escalations | critical |
| EM-OPS-02 | Risk, compliance and change management | Risk controls designed; audits passed; regulated delivery | "Will create risk" | Change-advisory boards, SOX/PCI/ISO/FDA evidence, audit trails, release approvals | medium |

### Strategy and organisation (STR)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-STR-01 | Team vision and roadmap | A multi-quarter plan the user wrote and drove | "Only executes others' plans" | QA strategy, automation roadmap, release-process transformation | high |
| EM-STR-02 | Org design and change leadership | Team structure designed or reorganised; a change adopted across groups | "Can't lead change" | Embedding QA in product teams, centralised-to-distributed QA, DevOps transformations | high |
| EM-STR-03 | Budget, headcount and vendors | Budget or headcount owned or influenced, vendor or tool decisions | "Can't own resources" | Tool licences, test labs and devices, outsourcing vendors, contractor headcount | medium |

### Collaboration and influence (COL)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-COL-01 | Product and design partnership | Worked with product to shape scope or the roadmap | "Will be an order-taker" | Acceptance criteria, release scoping, readiness reviews with PMs | high |
| EM-COL-02 | Upward and stakeholder management | Escalated honestly, managed executive expectations, reported status | "Political or trust risk" | Release go/no-go briefings, risk reports to executives, quality dashboards | high |
| EM-COL-03 | Influence without authority | Got teams that did not report to the user to change behaviour | "Can't move peers" | Getting dev teams to adopt quality gates, process standards across departments | high |
| EM-COL-04 | Communication | Writing, presenting, aligning many people | "Can't communicate at this level" | Release notes, process documentation, training, conference talks, posts | medium |

### Business impact (BIZ)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-BIZ-01 | Link to business outcomes | Engineering work tied to revenue, cost, customer or risk results | "Doesn't understand the business" | Fewer customer-facing defects, lower support load, faster time to market, avoided penalties | high |
| EM-BIZ-02 | Customer focus | Decisions shaped by customer data or contact | "Inward-looking" | Escaped-defect analysis, beta programmes, customer acceptance testing | medium |

### Culture and adaptability (CUL, ADP)

| ID | Competency | Strong evidence | Fear it answers | Where QA/RM evidence hides | Priority |
|---|---|---|---|---|---|
| EM-CUL-01 | Engineering culture and inclusion | Blameless practices, psychological safety, inclusive hiring | "Will damage culture" | Blameless release retros, quality as a shared responsibility | medium |
| EM-CUL-02 | Knowledge sharing and community | Talks, posts, internal guilds, mentoring programmes | "Low visibility as a leader" | QA guilds, conference talks, LinkedIn posts, onboarding programmes | medium |
| EM-ADP-01 | Ambiguity and turnarounds | Created structure where none existed; took over a struggling team | "Needs everything defined" | Built the first QA or release function, rescued a failing release process | high |
| EM-ADP-02 | Learning and transition evidence | Deliberate steps toward engineering management | "This is just a title change" | Acting EM periods, dev-team leadership, management training, EM-style responsibilities taken on | high |

## Transition fears to check explicitly

Hiring managers reading a QA or Release Management candidate for an EM role usually have these unspoken fears, so the coverage map must say for each whether the evidence answers it:

1. Will they drive technical and product decisions, or keep running process under a bigger title? (EM-TEC-01, EM-DEL-03, EM-COL-01)
2. Have they managed engineers who build product, and handled their performance and growth? (EM-PPL-01, -03, -04)
3. Can they own delivery outcomes, not just gate them? (EM-DEL-01, EM-STR-01)
4. Will developers see them as technically credible? (EM-TEC-04)

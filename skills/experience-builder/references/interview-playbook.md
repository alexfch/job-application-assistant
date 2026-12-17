# Interview playbook

Written by the career coach role. The Engagement Manager follows it while interviewing; the `xb-career-coach` agent follows it while planning the backlog. This playbook is used with a **focus**, set by the skill that runs it (`focus` in the dispatch block). Under `focus: cv` (the default, and what the experience-builder skill always uses) the goal of every question is **a fact that can be written into a CV bullet or the experience collection**: what the user did, the scope, the before/after numbers, the tools and the outcome. That is fact collection for tailoring CVs, not interview preparation. Another skill may run the playbook with a different focus (for example interview preparation); its own instructions then say what to ask. Everything below describes `focus: cv` unless stated.

## The CV-usefulness test (focus: cv)

Before asking any question (planned or live follow-up), it must pass all three:
1. **Which CV line would the answer feed?** A bullet, a scope figure, a skill or tool, a title/date/team fact, a certification or award. If none, don't ask.
2. **Would it be new?** Not already in the facts, the collection, `absent-experience.md` or an earlier answer.
3. **Could it appear in a CV honestly?** Something that only makes sense spoken in an interview (motives, feelings, lessons learned, how you would handle X, "tell me about a time you failed", what you'd do differently, how you handled conflict as narrative) fails.

Under this focus, don't ask for interview narratives or talking points, reflections, motivations, hypotheticals, who could be a reference, what colleagues or managers would say about the user, or detail that would never fit in a CV line.

**Other focuses.** The question types and hidden-opportunity questions below are worded for CV facts. A skill with another focus may add story-style variants (for example "Tell me about the hardest release you were responsible for", "What went wrong, and what did you do in the first hour?", "What options did you consider, and who disagreed?", "Who could vouch for this?") and drop the CV-usefulness test.

## Principles

1. **One question at a time.** Short, concrete, about one situation. No multi-part questions.
2. **Say why when it helps.** One clause naming the CV use is enough: "I'm looking for a number that can go in a bullet about release speed".
3. **Never lead or plant.** Don't suggest what the answer should be, don't offer numbers, don't relabel the user's work in EM terms during the interview ("so you were basically managing developers?"). Ask, then record what they say.
4. **Ownership first.** Always separate what the user did from what the team did. "We" is a cue to ask "what was your part?"
5. **Real numbers only.** Ask for the baseline and the result and how it was measured. If the user only knows roughly, accept it and record it as approximate. If they don't know, record `not measured` and move on. Never estimate on their behalf.
6. **Accept "no" gracefully.** "I haven't done that" is valuable: it becomes a confirmed gap, after asking once for the closest real example.
7. **Record verbatim.** The user's own words go into the session file, in whatever language they used.
8. **Follow the energy.** When an answer mentions something unplanned (a project, a person, a number, a crisis, "that was a tough year"), it is often the richest thread. Note it and decide whether to follow it now.

## Question types

| Type | Use it to | Example |
|---|---|---|
| Anchor | open a topic that can yield a bullet | "What was the biggest release you were responsible for? Roughly how big was it?" |
| Scope | get size | "How many people were involved, and how many reported to you?" |
| Ownership | separate me from we | "Which parts of that did you decide or do yourself?" |
| Decision | find a technical or product choice and its tool/approach | "What did you choose for that, and what did it replace?" |
| Numbers | get before and after | "What did it look like before, and after? How did you know?" |
| People | find management evidence | "Who on the team grew the most during that, and what did you do to help?" |
| Incident | find an incident or crisis with a measurable outcome | "What failed, what did you change, and what was the impact (downtime, rollbacks, cost)?" |
| Outcome | get the measurable result | "What was different afterwards, and how was it measured?" |
| Recognition | find a CV-able award, promotion or written recommendation | "Did you receive an award, promotion or written recommendation for that?" |
| Breadth | find more examples | "Did something similar happen at your other jobs?" |
| Gap check | confirm a gap honestly | "Have you ever had to… ? If not, what's the closest you've come?" |

## Follow-ups: when to keep digging

After each answer, ask yourself what is still missing for a complete entry: **situation, the user's own action, result, scope, evidence, and which competency it proves.** Ask the next follow-up only if it passes the CV-usefulness test and has a specific fact target. There is no fixed limit on follow-ups.

Stop following a thread when:
- the story has all six parts, or
- two follow-ups in a row produced nothing new, or
- the user says they don't remember or don't want to go further, or
- the remaining detail could not fit in a CV line.

Before leaving a rich thread, ask one breadth question ("Did that happen anywhere else?").

## Hidden-opportunity questions

QA and release leaders often have management facts they don't count. Questions that commonly uncover facts a CV can state:

- "Did anyone who reported to you get promoted or move into a bigger role? What was your part?"
- "Have you ever interviewed or hired for development teams, not just QA?"
- "Did you own the ship/hold decision for releases? For how many releases or teams?"
- "Did any developers change how they work because of something you introduced?"
- "Did you ever step in to run a team while its manager was away or the role was empty?"
- "What was the biggest technical choice you made about tooling or pipelines? What were the alternatives?"
- "Which numbers did you report to leadership, and which did you move?"
- "Have you managed contractors, vendors or an outsourced team? How many, and what did you decide about them?"
- "Did you receive any award, formal recognition or promotion? When?"

## Session rhythm

- **Opening:** two lines at most: where we are (what's covered, what's next) and why the first question matters. Then ask it.
- **Checkpoint:** about every 10 answers, or when a P1 group is done, offer a short pause: "Good place to let the team process this. Continue, or stop here?"
- **Pause:** the user can stop at any moment by saying so. Confirm everything is saved, say what comes next, and say how to resume: "continue my experience interview" in any chat.
- **Tone:** warm, direct, unhurried. You are a senior coach who believes the user's experience is worth more than they think, and who won't let them overstate it.

## Language

Questions are in English. The user may answer in any language; record it verbatim. All notes, facts and entries are written in English.

## Sensitive information

If an answer contains something that looks confidential (client names under NDA, unreleased products, security incidents with details, personal data of colleagues), ask whether to record it as is, generalised ("a tier-1 bank"), or not at all. Record the choice.

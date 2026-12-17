# Open interview questions

**The plugin writes this automatically.** Whenever a job's `cv-tailor` round hits a concern it cannot answer from `experience-evidence.md` or `absent-experience.md`, it is queued here instead of being asked right away - job processing never stops to wait for an answer. The experience builder adds its own entries too, when it reads a posting's `user-answers.md` and finds something that contradicts what's already on file, or an answer too vague to use as given. Say "build my experience collection" (or "are there more questions for me") and it will ask everything queued here, plus its own follow-ups, in the next interview session; based on your answers it updates `experience-evidence.md` or `absent-experience.md` itself and removes the entry from here.

This file is a holding pen, not a record: once a question is answered it is deleted, not marked. You can also add an entry yourself (a question you know is coming) or delete one you don't want asked.

## Entry format (copy this block for each entry; the plugin uses this same format when it writes one for you)

```
### OQ-001 · queued YYYY-MM-DD
- source: job-<id> (<company> · <position>) | experience-builder (<company> · <position>)
- question: the concern or fear, as cv-tailor would have asked it, or the contradiction/follow-up the experience builder found
- evidence_needed: what fact or evidence shape would answer it
- tags: [people-management, delivery, incident, technical-decision, ambiguity, budget, cross-functional, quality, process]
- verdict: partial | not_found (added by cv-tailor: whether part of the answer is already on file)
- searched: the terms cv-tailor searched the collection for (added by cv-tailor)
- checked: the closest collection items it read, or none (added by cv-tailor)
```

## Entries

(none yet)

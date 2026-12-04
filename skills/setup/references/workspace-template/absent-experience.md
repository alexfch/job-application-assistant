# Absent experience

**The plugin writes this automatically.** Whenever a review raises a concern the `cv-tailor` agent cannot answer from `experience-collection.md` or your base CV, and you tell it you don't have that experience, it is recorded here - so the next job that needs the same kind of evidence does not ask you the same question again. You can also add, edit or retire an entry yourself (for example to pre-declare a known gap before your first run, or to retire one once you actually gain that experience).

This file is the mirror image of `experience-collection.md`: that one is every "yes," this one is every confirmed "no." Before asking you anything, `cv-tailor` checks both - `experience-collection.md` first, then this file - and only asks when a concern matches neither.

## Rules

- One entry per confirmed gap. Record what was actually asked and what you actually said; never soften a "no" into a maybe.
- If you later gain the experience, add it to `experience-collection.md` and mark the matching entry here `status: retired` (or delete it) - a `retired` entry is never matched.
- A future concern does not have to use the same words to match an entry here: `cv-tailor` matches by meaning, the same way it matches a concern to an `experience-collection.md` entry.

## Entry format (copy this block for each entry; the plugin uses this same format when it writes one for you)

```
### ABS-001 · confirmed YYYY-MM-DD
- source: job-<id> (<company> · <position>) | you
- question: the concern or fear, as it was actually asked
- tags: [people-management, delivery, incident, technical-decision, ambiguity, budget, cross-functional, quality, process]
- answer: "your words, verbatim"
- status: active
```

## Entries

(none yet)

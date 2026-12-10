# CV tailoring rules

**Check these defaults and change them to match your CV.** The `cv-tailor` agent reads this file on every run and follows it. Every rule here is a hard rule for the tailored CV. Edit the values, delete rules you do not want, or add your own in the same style. Only you edit this file.

The tailored CV is always an edited copy of your base CV. The tailor changes **words**, never the look or the structure. These rules cover how bullets are written and how the CV is laid out. The honesty rules (only facts from your base CV, your experience collection and your answers; never invent a number) are built into the agent and always come first: a rule below never permits a claim your sources do not support.

## Length

- **Page limit: 2 pages** (the measurement is the rendered PDF page count).
- **Spare room:** when the CV's font is not installed on the machine that renders it, the page count can differ from Word. In that case leave at least **3 lines** free at the end of the last page, and tell the user the count is approximate.

## How bullets are written

Write every bullet the tailor adds or rewords as a **value proposition**: it tells the hiring manager what changed for the business or the team because of you, not what you were assigned.

- **Result first, then the action.** "Cut the release cycle from 14 to 5 days by redesigning the pipeline", not "Responsible for the release process".
- **Pick the result that answers this posting.** Choose the outcome that speaks to the reviewer's concern for this job (scale, ownership, predictability, growing people, technical judgment).
- **Show the before and after, and the scope** (team size, number of releases, users, budget) when your sources state them. If they do not, leave the number out and let the tailor ask you; never estimate.
- **Strong verbs, no hedges.** Avoid "responsible for", "helped", "supported", "exposure to", "involved in".
- **One idea per bullet, one or two lines.** Short bullets also help the page limit.
- **Use the posting's own words where they are true for you** (for example "delivery predictability", "engineering managers") so a recruiter's keyword scan recognises them, without copying its sentences.
- **Same tense and style as your base CV.** Your base CV is the style example: a new bullet copies the shape, length and voice of the bullets around it.
- **Write at the level of the role.** Name the outcome and the lever you pulled (a process, a framework, a team structure), not a list of the parts that were built. Tool names go in the CV's skills or tech-stack lines, not in a bullet, unless the posting asks for that tool.
- **No proof inside a bullet.** Leave out dates of evidence, employer names of side projects and qualifiers like "as the sole contributor" or "confirmed". The tailor records where each fact came from in `cv-tailoring-history.md`.
- **Small edits.** To bring in a posting's words, swap words rather than adding a clause. A reworded bullet grows by at most **5 words**; a new bullet is no longer than the bullets around it.
- **Change a bullet only for the job.** Reword or add a bullet only to answer what the job description asks for or the hiring manager's likely fears behind it, not just to add detail from the experience collection.
- **Choose proof this posting values.** Answer each fear or concern with the experience a hiring manager for this posting would care about. If your only proof is off-topic for this posting, leave it out; the tailor lists the concern as not edited so you can see what is still open.

## What may be changed

- Wording of bullets and summary text, in the style above, to match the job description.
- Which bullets are kept, shortened or merged, by relevance to the job description.
- The headline under the name: it should fully repeat the position title from the job posting.

## What must never be changed

- **Fonts:** family, size, colour, bold, italic and underline of any existing text stay as in the base CV.
- **Layout:** margins, line spacing, paragraph spacing, columns, page size, headers and footers stay as in the base CV.
- **Structure:** no section is added, removed, renamed or reordered. No employer, role, degree or date is removed. Tables, text boxes, horizontal lines and other drawn objects stay where they are.
- **Employment-history job titles, employers and dates.**
- Sections listed in `cv.protected_sections` in `config.yaml`.

## How to make the CV fit the limit

Work through these in order and stop as soon as the CV fits:

1. Tighten the wording of bullets (remove filler, keep every number and fact).
2. Merge two closely related bullets into one.
3. Remove the bullets that are least related to the job description and to the hiring manager's concerns, oldest roles first. Never remove the only evidence for a concern the reviewer raised.
4. Keep at least **2 bullets** under each role, and keep the role's entry itself.

Never use a smaller font, tighter spacing, narrower margins or a different layout to make the CV fit. If it cannot be made to fit within these rules, report it instead of breaking a rule.

## Consistency checks

- Paragraphs, bullets and table rows are not broken: no heading alone at the bottom of a page, no table row or bullet split across two pages, no empty section.
- Bullet style, date format and spacing are the same throughout and match the base CV.
- No tracked changes, comments or highlighted leftovers.
- Every added or reworded bullet follows the bullet-writing rules above.
- The contact details match `candidate.*` in `config.yaml`.

---
name: setup
description: "One-time setup of the job-application workspace in the user's project folder: interview the user for preferences and save config.yaml, add the experience-collection template, explain how to provide the base CV (file name must end with base-cv), and sign in to the job sites in the configured browser. Use when the user asks to 'set up the job application assistant', 'configure my job search', 'update my preferences', 'add a job site login', 'my LinkedIn session expired', 'add an exception', 'ignore this concern/requirement from now on', 'stop flagging X', or when process-job-postings finds no valid config.yaml."
---

# Setup

Run once before any job processing. Build the workspace in the **project folder** (the folder connected to this session is the workspace root) and write `config.yaml` from what the user tells you. Keep the conversation in plain language; do not show file paths, schema fields or commands unless asked. Ask only what cannot be defaulted, and show the filled-in result for confirmation instead of interrogating field by field.

If `config.yaml` already exists, first run `python3 -I ${CLAUDE_PLUGIN_ROOT}/scripts/migrate_workspace.py <root>` (a preview; it changes nothing). On `migration needed` the workspace has the layout from before 0.7.0: tell the user what will move, and only on their yes run it again with `--apply`. Then ask what to change (preferences, sites and logins, default persona and personas mapping, concern exceptions) and edit only that part.

**Concern exceptions.** When the user asks to add an exception, stop flagging something, or never treat a specific recurring concern as a blocker again (for example a degree requirement they do not hold, or a hiring-manager persona reading their QA/test leadership as not "real" engineering leadership) — add it as one new entry, in the user's own words, to `cv.ignored_concerns` in `config.yaml`. Do not add it to `preferences.must_haves`, `preferences.deal_breakers` or `tailoring-rules.md`: those govern the job posting or the CV's wording, not what a persona review is allowed to raise as a concern. `persona-reviewer` matches each entry there by meaning against the fears and must-haves it is about to raise, before the verdict and before anything reaches `cv-tailor` or the user. Show the user the new line for confirmation; do not remove or reword an existing entry unless they ask to.

## 1. Workspace

1. Use the project folder as the root. If this session cannot read and write it, request access (or ask the user to add the folder in the desktop app) before continuing.
2. Build this structure from `references/workspace-template/` (the template folder is flat; the table says where each file goes). Never overwrite an existing file without asking.

   | Template file | Goes to | What it is |
   |---|---|---|
   | `config-template.yaml` | `config.yaml` | Preferences and settings (step 2) |
   | `README.md`, `.gitignore` | the root, as is | |
   | `experience-evidence.md` | `experience-collection/` | A guided template for the user to fill in themselves, or by the experience builder (step 3) |
   | `absent-experience.md` | `experience-collection/` | Starts empty. The plugin writes to it whenever the user tells it they don't have some experience, so later jobs don't ask the same question twice (step 3) |
   | `open-interview-questions.md` | `experience-collection/` | Starts empty. Whenever a tailoring round hits a concern it cannot answer, the question is queued here instead of asked on the spot, and the experience builder clears it later (step 3) |
   | `tailoring-rules.md` | `tailored-resumes/` | The rules the `cv-tailor` agent follows when it writes and lays out the CV. These are defaults: **tell the user to read it and adjust it to their CV** (step 3) |
   | `handoff-template.md`, `tracker.csv` | `tailored-resumes/` | Layout of each posting's application summary; one row per posting |

3. Create an empty `personas/` folder in the root. Built-in personas live in the plugin; this folder is for the user's own.
4. Copy `${CLAUDE_PLUGIN_ROOT}/schemas/config.schema.json` next to the config as `config.schema.json` (the first line of the template points editors at it). If the variable is not expanded, locate the file with Glob.

## 2. Preferences interview -> `config.yaml`

Rename `config-template.yaml` to `config.yaml` and fill it from the user's answers. Ask in short groups (at most four questions per AskUserQuestion call); use free text where the answer is a list or a number. Pre-fill defaults from the template.

1. **Candidate:** name, current title, location, contact details, years of experience by function, work authorization.
2. **Role:** target titles, seniority levels, work mode, allowed countries and cities, onsite days, working-hours window (ask only if remote/hybrid is in scope: are they fine with a team based in another timezone as long as actual required hours stay inside a window in their own local time? If so fill `work_hours.home_timezone` as an IANA name and `work_hours.acceptable_window`; leave the whole block out if they don't want this checked at all), compensation floor and target with currency, acceptable employment types. If more than one country is allowed, ask whether the acceptable employment types differ by country (for example full-time or contract at home, contract-only elsewhere because they are not authorized to work there as an employee) and fill `employment_types_by_country` per country if so, leaving it empty when one list covers every allowed country. **Do not fill in a country here just because `candidate.work_authorization` already covers it** — the job-screener widens the general `employment_types` list with `full-time` on its own for any country where work authorization shows they can already be hired as an employee; only use `employment_types_by_country` for a country where their acceptable types genuinely differ from that (including deliberately narrower than what their work authorization would allow). Mention, once, that a contract posting from a country other than their own will also be checked for the posting's own residency requirement (for example "US-based candidates only"), separately from this preference, and that residency is unaffected by work authorization (it is about where they physically are, not whether they are legally allowed to work).
3. **Company:** size range, preferred stages, Glassdoor thresholds, red flags that should close a job (layoffs window, runway, leadership churn, custom), blocklist and dream companies, org-structure notes.
4. **Strictness:** which criteria are only soft flags (`screening.soft_filters`). Explain in two sentences: a miss on a job criterion closes the job unless it is soft; for companies, a clean result continues automatically, while red flags or uncertainty are always put to the user, who decides. Blocklisted companies are skipped without asking.
5. **Default hiring manager persona** (`personas.default_id`): the persona used whenever the hiring manager cannot be identified.
   - List the personas available in the plugin by reading the frontmatter of each file in `${CLAUDE_PLUGIN_ROOT}/personas/` (skip names starting with `_`, and skip `recruiter`: the recruiter screen is a fixed first phase, never a hiring-manager fallback): id, display name and one line on who they are. Offer them as choices together with a final option **"I'll define my own persona"** (the user can also type anything via Other). If there are more personas than the question can hold, list them in text and ask for an id.
   - **Built-in chosen:** set `personas.default_id` to its id.
   - **Own persona chosen:** ask which position it is, then build it with the `persona-builder` skill (it drafts the persona, shows it to the user for approval, saves it in `<root>/personas/` and can set it as `personas.default_id`). Until `config.yaml` is valid, keep `default_id` at a built-in id and switch it once the persona file is saved.
   - Then ask whether they also want a size-based fallback (for example a CTO persona under 100 employees), and fill `personas.size_fallback` if so.
6. **Background:** current function, target function, and 2-3 honest sentences on why the switch is credible. Never write this for the user.
7. **CV rules:** output formats, maximum review rounds. Mention, once, that the tailor always rewrites the headline under the candidate's name to the posting's position title and never touches employment-history titles — this is fixed in `tailoring-rules.md`, not a setting to choose here.

Validate: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate_config.py <root>/config.yaml`. Fix each reported path with the user and rerun until it prints `config OK`.

## 3. Base CV, experience collection and tailoring rules (the user provides or checks all three)

You do **not** create the base CV or write the experience entries. Ask the user to do it, and explain:

- **Base CV:** a Word file (`.docx`) saved in the `tailored-resumes` folder of the project. The name can start with anything but must **end with `base-cv`**, for example `Jane Doe. Engineering Manager-base-cv.docx`. There must be exactly one such file. The pipeline finds it by that ending, never edits it, and works on a copy per job. For `.pages` or `.pdf`, ask the user to export to Word first.
- **Experience collection:** `experience-evidence.md` is a template with the entry format, prompts and an example. Explain that it is the only source of facts, besides the base CV, that the tailor may use, so the more real, specific accomplishments they add (with their real numbers), the stronger and more honest the tailored CVs will be. Tell them it can be filled in two ways, now or later: by themselves, or by the **experience builder** ("build my experience collection"), which reads their documents (CVs, LinkedIn export, decks, docs, reviews), interviews them and adds an entry only after they approve it. Nothing else in the plugin writes to it.
- **Absent experience:** `absent-experience.md` starts empty and works the other way round - tell the user they never need to fill it in. The plugin (or the experience builder, once they decline a deferred question) records a confirmed "no" there itself; before treating a concern as new, `cv-tailor` checks this file the same way it checks `experience-evidence.md` (a "yes"), so a gap already confirmed on one job is never asked again on another. They can still edit it themselves - to pre-declare a known gap, or to retire an entry once they actually gain that experience.
- **Open interview questions:** `open-interview-questions.md` also starts empty and needs no filling in. Tell the user plainly that job processing never pauses to ask them a new question: whenever a tailoring round hits a concern the collection and `absent-experience.md` don't already cover, it queues the question here and keeps going with what it has. Say "build my experience collection" (or "are there more questions for me") any time to have the experience builder ask everything queued, plus its own follow-ups, and clear it from this file as each one is answered.
- **Tailoring rules:** `tailoring-rules.md` was copied into the workspace with **default** rules (how bullets are written as value propositions, 2-page limit, fonts, layout and structure that must never change, how to cut bullets to fit). Tell the user plainly that these are only defaults and that they must read the file and update it to match their CV and preferences, because the `cv-tailor` agent follows it on every draft. Explain that the tailor shortens or removes the least relevant bullets to fit, and never changes fonts, spacing or structure. Only the user edits this file.

Check whether the base CV is in place. If it is not yet, say so and continue; the first run will stop and remind them. If it is there, you may pre-fill `candidate` fields in the config from it, confirming each with the user.

## 4. Document tooling

The pipeline renders the CV to check page counts and to export the final PDF; it does this through LibreOffice headless (`soffice`), never by driving Microsoft Word, which is sandboxed on macOS and will leave scratch documents open or block on a file-access prompt.

1. Check `which soffice`. If missing, tell the user it is required — without it, every run's page-count check and PDF export will fail — and ask whether to install it now with:
   ```
   brew install --cask libreoffice
   ```
   Only run it after they say yes; if they decline, tell them the pipeline will refuse to run until it's installed (`process-job-postings` checks again at its own pre-flight).
2. Check `which pandoc`. If missing, ask the same way before running:
   ```
   brew install pandoc poppler
   ```
   (this also installs `pdftoppm`, used for visual page QC). If the user has `python-docx` instead (`python3 -c "import docx"` succeeds), pandoc is optional — mention that but still offer it, since it's the more reliable path.
3. If any install fails or the user prefers to do it themselves, tell them the exact commands above and move on; do not block the rest of setup on it.
4. **Font rendering (macOS only, after `soffice` is confirmed installed):** `which soffice` only proves the binary exists, not that it renders fonts correctly — on macOS, LibreOffice's headless mode can fail to see the system font folders and silently substitute a fallback font (for example the CV's real Helvetica coming out as Linux Libertine in the PDF), which throws off the page count the `cv-tailor` fit loop relies on, and `fc-list` (used by the same fit-check step) misreports installed fonts for the identical reason. Skip this item entirely when `uname -s` is not `Darwin`.
   - Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check_fonts.py probe --font Helvetica` (use a font actually in the user's base CV if you know it by now; Helvetica is a reasonable default otherwise). If `result.matched` is `true`, fonts render correctly already — say nothing further and skip the rest of this item.
   - If `matched` is `false` (or the probe errors because `pdffonts` is missing — see item 2), tell the user plainly what was found (`result.found`) versus what was expected, and that tailored CV page counts could be wrong until this is fixed. Ask whether to apply a fix that's local to this project only.
   - On yes: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check_fonts.py write-fontconfig --path <root>/.fontconfig/fonts.conf`, then re-probe with `--fontconfig-file <root>/.fontconfig/fonts.conf` to confirm `matched` is now `true`.
     - **Confirmed:** `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check_fonts.py set-env --settings <root>/.claude/settings.local.json --key FONTCONFIG_FILE --value <root>/.fontconfig/fonts.conf` (this only adds/updates that one key; it never touches any other setting in that file). Tell the user this applies to every Bash command in this project from now on, a new session may be needed for it to take effect, and it can be undone by deleting the `FONTCONFIG_FILE` entry.
     - **Still not matched after the fix:** do not retry further. Tell the user plainly that PDFs may not visually match their Word file's exact font, that page counts are therefore an approximation, and that this is a LibreOffice/macOS limitation rather than anything about their CV.
   - On no: tell the user the pipeline will still run, but tailored CV page counts and PDF fonts may not match the original until this is fixed; `process-job-postings` will remind them at its own pre-flight.

## 5. Browser sign-in

State once: automated browsing can breach a site's terms and may get an account restricted; the plugin is read-only and paced, but the risk is the user's to accept. The browser profile holds live sign-in cookies, so keep it out of git and cloud sync.

- **Provider `playwright`:** confirm `npx` exists (`which npx`; ask the user to install Node if not) and that the `job-browser` tools are available (search with ToolSearch). The browser runs **visibly** with one persistent profile in `<workspace>/.browser-profile/` (hidden name, git-ignored). That single profile keeps the sign-ins for all sites at once, and the browser saves renewed cookies into it by itself, so there is no session file to export. A login stays valid until the site expires it, and then the plugin asks the user to sign in again. For each entry in `browser.sites` with `requires_login`, open its `login_url` in the visible browser and ask the user to sign in themselves, including two-factor prompts. **Never ask for or type a password.** After they confirm, verify by loading a signed-in page and checking for `logged_in_marker` or the absence of a login wall. Finally check that `<workspace>/.browser-profile/` now exists; if it does not, the plugin's `.mcp.json` path did not resolve to the workspace, so tell the user where the profile actually went and do not continue until it is inside the workspace or the user accepts the location. Confirm `.browser-profile/` is in the workspace `.gitignore`.
- **Providers `claude-in-chrome` / `built-in-browser`:** these reuse a browser the user is already signed into. Confirm the sign-in on each site there and verify the same way.
- To add a site later, append it to `browser.sites` (id, domain, login_url) and sign in again.

## 6. Finish

1. Offer `git init` in the workspace so changes are tracked; do it only if the user agrees.
2. Write `.setup.json` with the date and plugin version.
3. Tell the user, briefly, what was set up and what they still need to provide or check (base CV, experience entries, and **`tailoring-rules.md`: the defaults, such as a 2-page limit, are only a starting point, so they must check and update them**), and that they can then paste job links to start. Mention that every built-in persona is a heuristic archetype, not a verified profile: treat its verdict as a reasoned guess, not a certainty. Mention, once, that the first run will also research current hiring-market conditions for their own market (country, target role, seniority) and write `tailored-resumes/job-market-overview.md`, which the recruiter screen uses to judge gaps and tenure against real conditions instead of a fixed assumption; this refreshes automatically every `job_market_overview.refresh_months` (default 6) and can be turned off by setting `job_market_overview.enabled: false`. Mention that they can add a persona for any position later by asking for it ("build a persona for a Chief Product Officer and use it as the hiring manager").

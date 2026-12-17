# Dispatch prompts for the experience-builder team

Every agent prompt starts with this block, filled in:

```
workspace: <absolute path>
plugin_root: <absolute path of the plugin>
experience_dir: <workspace>/experience-collection/engagement
collection: <workspace>/experience-collection/experience-evidence.md
target_roles: <keys from target-profile.md>
mode: <mode>
focus: cv
```

`focus` tells the agents what the information is for. The experience-builder skill always sends `focus: cv`: collect only facts that can be used in a CV or the experience collection. Other skills (for example a future interview-preparation skill) may dispatch the same agents with another focus; the agents treat `cv` as the default when the line is missing.

Then add the mode-specific lines below. Agents are `job-application-assistant:<name>`. Run them with `run_in_background: false` when the next step depends on them; run independent ones in one message.

| Agent | Mode | Extra lines |
|---|---|---|
| `xb-resume-writer` | `discover` | `sources_folder`, `sources_description_file`, `only_sources: all` or a list of new names/URLs, `fetched_dir: <experience_dir>/fetched` |
| `xb-resume-writer` | `answers` | `from_answer: <first unprocessed INT id>`, `to_answer: <last INT id>`, `approvals_since: <date of last synthesis>` (rejections and edits that correct facts), `facts_used: <FACT -> EXP pairs from the last commit, or none>`, `posting_answers: <list of {posting_dir, company, position, sections} from user-answers.md not yet in posting_answers_processed, or none>` |
| `xb-engineering-leader` | `matrix` | `seed: <plugin_root>/skills/experience-builder/references/em-competency-matrix.md`, `personas_dir: <plugin_root>/personas`, `config: <workspace>/config.yaml or none` |
| `xb-engineering-leader` | `coverage` | `changed_facts: <FACT id range or "all">` |
| `xb-engineering-leader` | `closing` | none |
| `xb-career-coach` | `plan` | `playbook: <plugin_root>/skills/experience-builder/references/interview-playbook.md`, `asked_since_last_plan: <ids from state.yaml>`, `sessions_to_reconcile: <session files since last plan>` |
| `xb-career-coach` | `closing` | `playbook: ...` |
| `xb-knowledge-engineer` | `draft` | `format: <plugin_root>/skills/experience-builder/references/entry-format.md`, `facts: <FACT ids with status candidate, or "all candidate">` |
| `xb-knowledge-engineer` | `commit` | `format: ...`, `approvals_since: <line number or date in approvals.md>`, `validator: <plugin_root>/scripts/validate_experience.py` |

Every agent returns:

```
RESULT
agent: <name>
mode: <mode>
status: done | needs_input | error
summary: <one line, max 30 words>
artifacts: <files written>
counts: <mode-specific, for example facts_new=14; sources_processed=9; needs_export=2>
for_engagement_manager:
- <anything the Engagement Manager must act on: confirmations to ask, sources to fetch, conflicts, questions to ask now>
```

Agents never talk to the user. Anything they need from the user goes in `for_engagement_manager`.

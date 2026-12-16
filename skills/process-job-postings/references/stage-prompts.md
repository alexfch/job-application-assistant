# Stage prompts

Send each agent a prompt built from this template. Use the real values from the ledger (`pipe next` output) and the workspace. Always use absolute paths.

```
Run stage <stage> for <job_id>.
workspace: <abs workspace path>
config: <abs workspace>/config.yaml
job_dir: <abs workspace>/.pipeline/<run>/<job_id>
posting_dir: <abs posting folder>                  # from `set` values; every stage after intake
provider: <browser.provider from config>          # browser stages only
url: <posting url>                                # intake only
company: <company>   position: <position>         # from `set` values, once known
Reply with the RESULT block(s) from your instructions and nothing else; details belong in your files.
```

Stage-specific additions:

| Stage | Add |
|---|---|
| `intake` | `url`, and `screening_rules: <path>` when the claimed task has one (copy it as printed) |
| `company` | `company` |
| `recruiter_review` / `recruiter_review#N` | `persona_id: recruiter`, `persona_file:` resolve `<workspace>/personas/recruiter.md`, else `${CLAUDE_PLUGIN_ROOT}/personas/recruiter.md` (locate with Glob if the variable is not expanded) — `recruiter` is chosen by id directly, never through `hiring-manager-identifier`'s resolution order, since it runs before that stage; `round: <N>`, `cv_path:` `<job_dir>/cv/draft-cv.<ext>` if it already exists, otherwise `base_cv` |
| `hiring_manager` | `company` |
| `review` / `review#N` | `persona_id: <meta.persona_id>`, `persona_file: <meta.persona_file>` (absolute path), `round: <N>`, `cv_path:` `<job_dir>/cv/draft-cv.<ext>` if it already exists (the recruiter phase or an earlier round already tailored it), otherwise `base_cv` |
| `tailor#N`, `recruiter_tailor#N` | `mode: tailor`, `base_cv: <abs path>`, `round: <N>`, `concerns_file: <job_dir>/reviews/round-<N-1>.md` |
| `finalize` (agent `cv-tailor`) | `mode: final`, `company`, `position`, `base_cv`, `verdict: INTERVIEW | PASS-override` |

The round number `<N>` is one continuous counter for the whole job: the recruiter screen takes rounds 1..R, and the hiring-manager review continues at R+1 — this is what makes `<job_dir>/cv/draft-cv.<ext>` and `<job_dir>/reviews/round-<n>.md` a single shared sequence across both phases, so `persona-reviewer` and `cv-tailor` need no awareness of which phase they are in. The bare `recruiter_review` is always round 1. The bare `review` (the hiring-manager phase's first dispatch, not a `#N` continuation) is round `<meta.rounds> + 1` — `meta.rounds` is set to the recruiter screen's last round number right before it, whatever verdict ended it, so this is never ambiguous.

**`job-market-researcher`** is dispatched directly from Step 0 pre-flight, not through the ledger (there is no `job_id`, no browser lane, nothing per-job about it):

```
Build the job market overview for this workspace.
workspace: <abs workspace path>
config: <abs workspace>/config.yaml
Finish with the RESULT block exactly as specified in your instructions.
```

Wait for its result before continuing to Step 1; do not launch it `run_in_background` alongside the per-job stages, since the first job's `recruiter_review` needs the file it writes.

Rules:
- The subagent type is `job-application-assistant:<agent-name>`.
- Launch every task claimed by one `next` call in the same message, `run_in_background: true`.
- Do not paste artifact contents into the prompt; agents read files themselves.
- Never pass secrets. Browser agents inherit the session from the configured provider.

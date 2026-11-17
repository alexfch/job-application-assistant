# Stage prompts

Send each agent a prompt built from this template. Use the real values from the ledger (`$PIPE next` output) and the workspace. Always use absolute paths.

```
Run stage <stage> for <job_id>.
workspace: <abs workspace path>
config: <abs workspace>/config.yaml
job_dir: <abs workspace>/.pipeline/<run>/<job_id>
posting_dir: <abs posting folder>                  # from `set` values; every stage after intake
provider: <browser.provider from config>          # browser stages only
url: <posting url>                                # intake only
company: <company>   position: <position>         # from `set` values, once known
Finish with the RESULT block exactly as specified in your instructions.
```

Stage-specific additions:

| Stage | Add |
|---|---|
| `intake` | `url` |
| `company` | `company` |
| `hiring_manager` | `company` |
| `review` / `review#N` | `persona_id: <meta.persona_id>`, `persona_file: <meta.persona_file>` (absolute path), `round: <N>`, `cv_path:` the detected `base_cv` for round 1, otherwise `<job_dir>/cv/draft-cv.<ext>` |
| `tailor#N` | `mode: tailor`, `base_cv: <abs path>`, `round: <N>`, `concerns_file: <job_dir>/reviews/round-<N-1>.md`; on a continuation also `answers_file: <posting_dir>/user-answers.md` and `accepted_gaps:` |
| `finalize` (agent `cv-tailor`) | `mode: final`, `company`, `position`, `base_cv`, `verdict: INTERVIEW | PASS-override` |

Rules:
- The subagent type is `job-application-assistant:<agent-name>`.
- Launch every task claimed by one `next` call in the same message, `run_in_background: true`.
- Do not paste artifact contents into the prompt; agents read files themselves.
- Never pass secrets. Browser agents inherit the session from the configured provider.

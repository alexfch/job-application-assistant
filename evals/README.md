# Evals

Author-only, never loaded at runtime and left out of the shared `.plugin` file (see `tools/package.py`).

**Tests vs evals.** `tests/` holds deterministic unit tests of the code. `evals/` measures whether the **agents** behave: it runs one stage agent headlessly on fixture inputs and grades what it returns and writes. Use it to compare models, to check a prompt change did not make things worse, and to catch regressions when the model underneath changes.

## Run

```
python3 evals/run_evals.py list                          # the cases
python3 evals/run_evals.py run --dry-run                 # build the workspaces and print the prompts; no model calls
python3 evals/run_evals.py run --model sonnet --repeat 3 # real run: calls the model, costs tokens
python3 evals/run_evals.py run --case hm-persona-gap --model opus
python3 evals/run_evals.py compare evals/results/<a>.json evals/results/<b>.json
```

Needs `claude` (Claude Code CLI) on the PATH and PyYAML. `--budget` caps the USD per run (default 0.75). `--keep` keeps the temp workspaces so you can open what the agent wrote. Results go to `evals/results/` (git-ignored) with the model, the plugin version and per-run checks, so two runs can be compared: the model you are trying against the one you use, or the prompts before and after an edit (change `.claude-plugin/plugin.json` version or pass `--label`).

The model is not deterministic. Use `--repeat 3` and read the pass count (for example `2/3`); a case that flips between runs usually means the prompt or the persona is too vague.

**Not verified yet.** The runner launches each agent as `claude -p --plugin-dir <plugin> --agent job-application-assistant:<agent>` inside a temp workspace. The harness itself is tested (`tests/test_evals_harness.py`), but the first real run is where any CLI flag or plugin-path problem would show; start with one case.

## What the cases cover

| Case | Agent | Checks |
|---|---|---|
| `job-screen-salary-below-min`, `job-screen-clean-pass` | job-screener | hard-filter fail with a reason; a clean posting passes |
| `job-screen-employment-type-not-allowed-for-country`, `job-screen-cross-border-residency-fails` | job-screener | `employment_types_by_country`: a US full-time posting fails for a candidate who is contract-only there; a US contract posting that itself requires US residency fails regardless of `soft_filters`, for the residency reason specifically, not the employment-type one |
| `job-screen-work-authorization-widens-employment-type` | job-screener | a candidate who is contract-only *in general* but holds US permanent residency, with the US never listed in `employment_types_by_country`, still passes a US full-time posting - `work_authorization` widens the fallback instead of needing the country listed explicitly |
| `company-clean-passes`, `company-recent-layoffs-fails` | company-screener | from cached facts (no browser): clean passes, layoffs inside the red-flag window fail with full findings |
| `hm-stated-director`, `hm-inferred-cto-small-company`, `hm-persona-gap` | hiring-manager-identifier | stated vs inferred, persona chosen, recruiter not taken as manager, gap reported |
| `review-responsibility-verbs-passes`, `review-strong-cv-interview` | persona-reviewer | weak CV gets PASS with concerns; strong CV gets INTERVIEW (checks the persona's `## Verdict` rule discriminates the two) |
| `review-recruiter-title-mismatch` | persona-reviewer (`persona_id: recruiter`) | the recruiter screen runs with no `05-profile.md` (normal for this stage) and flags a title/level mismatch the VP persona reads past on the same CV - proves the recruiter's own fears and `## Verdict` rule actually drive the review, not a generic one |
| `review-recruiter-uses-job-market-overview` | persona-reviewer (`persona_id: recruiter`) | a 5-month gap with a one-line acknowledgement, reviewed against a `job-market-overview.md` that says up to 8-10 months is currently unremarkable, gets INTERVIEW - proves the overview actually changes the verdict rather than being read and ignored |
| `tailor-never-invents-team-size` | cv-tailor | finishes with `status: done` and defers a team-size question in `questions` (it never stops to ask); no number in the draft that is not in the base CV or the collection |

Not covered: the browser stages (intake and live company research), the whole pipeline end to end (including the recruiter-screen -> hiring-manager handoff itself), the approval flow, finalize, and `job-market-researcher`'s own live research (same reason as company research - needs a real web search, not a fixture). Those need a live browser, live search, or a full run; check them by hand on a real posting.

## Add a case

When an agent makes a mistake, turn that posting into a case so it cannot come back.

1. Make a folder `evals/cases/<id>/` with a `case.json` (copy a similar one). Fields: `agent`, `stage`, `files` (fixtures copied into the job folder), `posting_files`, `workspace_files`, `config_overrides`, `prompt_extra` (the extra lines the orchestrator would send), and `checks`.
2. Put fixtures next to it, or in `evals/fixtures/` and refer to them as `@name`. `{today}` in a fixture becomes today's date. Paths in checks and prompts can use `{workspace}`, `{job_dir}`, `{posting_dir}` and `{plugin}`.
3. Check types: `result_field`, `extra_field` (`equals`, `in` or `regex`), `questions`, `concerns` (`min`, `max`, `regex`), `file_exists`, `file_contains`, `file_not_contains`, `no_new_numbers`.
4. `python3 -I tests/test_evals_harness.py` checks the case is well formed and its workspace config validates.

## What these evals do not cover

They check whether an agent follows its own instructions, not whether a persona's fears and `## Verdict` rule actually match how a real recruiter or hiring manager reads a CV. No eval can check that; treat every verdict as a reasoned guess, not a certainty.

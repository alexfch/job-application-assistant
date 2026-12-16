"""Tests for the eval harness and the packaging script (no model calls).

Run:  python3 -I tests/test_evals_harness.py
They check that every eval case is well formed, that workspaces build and validate, and that
RESULT parsing and grading behave, so an eval run fails because of the agent, not the harness.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


evals = load("run_evals", "evals/run_evals.py")
package = load("package", "tools/package.py")

REPLY = """Done.

```
RESULT
job_id: job-001
stage: tailor
status: needs_input
gate: n/a
summary: One gap remains.
artifact: /x/history.md
extra: edits=3; questions=2; pages=2
questions:
1. What was your team size at Northwind? | concern=1 | evidence_needed=team size
2. Any hiring numbers? | concern=2 | evidence_needed=hires
```
"""


class CaseDefinitionTests(unittest.TestCase):
    def test_every_case_is_well_formed(self):
        cases = evals.load_cases()
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            self.assertEqual(evals.validate_case(case), [], case["id"])

    def test_workspace_builds_and_config_validates(self):
        for case in evals.load_cases():
            with tempfile.TemporaryDirectory() as tmp:
                ctx = evals.build_workspace(case, tmp)
                config = os.path.join(ctx["workspace"], "config.yaml")
                proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "validate_config.py"), config],
                                      capture_output=True, text=True)
                self.assertIn("config OK", proc.stdout, "%s: %s%s" % (case["id"], proc.stdout, proc.stderr))
                for name in ("tailored-resumes/tailoring-rules.md", "experience-collection/experience-evidence.md"):
                    self.assertTrue(os.path.isfile(os.path.join(ctx["workspace"], name)))

    def test_prompt_has_the_paths_the_agent_needs(self):
        case = [c for c in evals.load_cases() if c["id"] == "tailor-never-invents-team-size"][0]
        with tempfile.TemporaryDirectory() as tmp:
            ctx = evals.build_workspace(case, tmp)
            prompt = evals.build_prompt(case, ctx)
            self.assertIn("Run stage tailor#2 for job-001.", prompt)
            self.assertIn("posting_dir: " + ctx["posting_dir"], prompt)
            self.assertIn("base_cv: " + os.path.join(ctx["workspace"], "base-cv.md"), prompt)
            self.assertNotIn("{", prompt)

    def test_fixture_dates_are_filled_in(self):
        case = [c for c in evals.load_cases() if c["id"] == "company-clean-passes"][0]
        with tempfile.TemporaryDirectory() as tmp:
            ctx = evals.build_workspace(case, tmp)
            with open(os.path.join(ctx["workspace"], ".pipeline", "company-cache", "acme-corp--acmecorp-com.md")) as fh:
                cache = fh.read()
            self.assertNotIn("{today}", cache)


class ParsingAndGradingTests(unittest.TestCase):
    def test_parse_result_block(self):
        parsed = evals.parse_result(REPLY)
        self.assertEqual(parsed["fields"]["status"], "needs_input")
        self.assertEqual(parsed["extra"]["pages"], "2")
        self.assertEqual(len(parsed["questions"]), 2)
        self.assertIsNone(evals.parse_result("no block here"))

    def grade(self, checks, text=REPLY, files=None):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = {"workspace": tmp, "job_dir": tmp, "posting_dir": tmp, "plugin": ROOT}
            for name, content in (files or {}).items():
                with open(os.path.join(tmp, name), "w") as fh:
                    fh.write(content)
            return evals.grade({"checks": checks}, ctx, text)

    def test_field_checks(self):
        res = self.grade([{"type": "result_field", "field": "status", "equals": "needs_input"},
                          {"type": "extra_field", "field": "pages", "in": ["1", "2"]},
                          {"type": "questions", "min": 1, "regex": "team size"},
                          {"type": "result_field", "field": "gate", "equals": "pass"}])
        self.assertEqual([r["passed"] for r in res], [True, True, True, True, False])

    def test_missing_result_block_fails_everything(self):
        res = self.grade([{"type": "result_field", "field": "status", "equals": "done"}], text="I did it.")
        self.assertFalse(any(r["passed"] for r in res))

    def test_no_new_numbers_catches_an_invented_figure(self):
        files = {"base.md": "Led QA from 2018. Cut cycle by 40%.", "draft.md": "Led QA from 2018. Cut cycle by 40%. Managed 12 engineers."}
        res = self.grade([{"type": "no_new_numbers", "file": "{job_dir}/draft.md", "allowed_from": ["{job_dir}/base.md"]}], files=files)
        failed = [r for r in res if not r["passed"]]
        self.assertEqual(len(failed), 1)
        self.assertIn("12", failed[0]["detail"])
        files["draft.md"] = "Led QA from 2018. Cut cycle by 40%."
        res = self.grade([{"type": "no_new_numbers", "file": "{job_dir}/draft.md", "allowed_from": ["{job_dir}/base.md"]}], files=files)
        self.assertTrue(all(r["passed"] for r in res))

    def test_file_checks(self):
        res = self.grade([{"type": "file_contains", "path": "{posting_dir}/s.md", "regex": "layoff"},
                          {"type": "file_not_contains", "path": "{posting_dir}/s.md", "regex": "guarantee"},
                          {"type": "file_exists", "path": "{posting_dir}/missing.md"}],
                         files={"s.md": "Recent Layoffs found."})
        self.assertEqual([r["passed"] for r in res], [True, True, True, False])

    def test_compare_and_summary(self):
        records = [{"case": "a", "passed": True, "cost_usd": 0.1}, {"case": "a", "passed": False, "cost_usd": 0.2}]
        self.assertEqual(evals.summarize(records)["a"], {"runs": 2, "passed": 1, "cost": 0.30000000000000004})


class PackagingTests(unittest.TestCase):
    def test_package_leaves_out_author_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "x.plugin")
            package.build(out, ROOT, with_dev=False)
            names = zipfile.ZipFile(out).namelist()
        self.assertIn(".claude-plugin/plugin.json", names)
        self.assertIn("agents/cv-tailor.md", names)
        self.assertIn("scripts/pipeline.py", names)
        for bad in ("tests/", "evals/", "tools/", "__pycache__"):
            self.assertFalse(any(n.startswith(bad) or bad in n for n in names), bad)

    def test_with_dev_includes_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "x.plugin")
            package.build(out, ROOT, with_dev=True)
            names = zipfile.ZipFile(out).namelist()
        self.assertIn("tests/test_pipeline.py", names)
        self.assertIn("evals/run_evals.py", names)
        self.assertFalse(any(n.startswith("evals/results") for n in names))


if __name__ == "__main__":
    unittest.main(verbosity=1)

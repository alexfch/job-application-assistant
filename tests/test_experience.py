"""Tests for scripts/experience.py (full-text search over the experience collection)."""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
spec = importlib.util.spec_from_file_location("experience", os.path.join(ROOT, "scripts", "experience.py"))
experience = importlib.util.module_from_spec(spec)
spec.loader.exec_module(experience)

COLLECTION = """# Experience collection
<!-- schema: 2 -->

Header text that mentions Terraform and is not an item.

```
### EXP-999 · Example · Terraform in a fenced example
```

## Career timeline

### ROLE-04 · Acme · Head of QA · 2020-12 to 2023-03
- status: active
- scope: 15 team leads and more than 80 engineers, 10 reporting directly

## Skills inventory

| ID | Skill | Category | Depth | Last used | Evidence |
|---|---|---|---|---|---|
| SKL-007 | Grafana | tool | working | 2024 | EXP-018 |

## Entries

### EXP-018 · Acme · QA Lead · 2025
- status: active
- tags: [quality]
- action: Streamed K6 results into Elasticsearch and built Kibana dashboards.
- result: not measured
- relevance:
  - engineering-manager: Built observability dashboards.

### EXP-019 · Acme · QA Lead · 2024
- status: retired
- action: Ran a Kubernetes migration.

### EXP-020 · Acme · QA Lead · 2024
- status: active
- action: Aimed to shorten releases; introduced AI review and dashboards.

## Confirmed gaps

### GAP-02 · EM-OPS-01 · Running a production incident
- what is missing: Never led one from the start.
- do not claim: incident commander
"""


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "experience-evidence.md")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(COLLECTION)

    def run_cmd(self, command, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(experience.main([command, self.path, *args]), 0)
        return out.getvalue()


class SearchTests(Base):
    def test_finds_a_fact_that_is_only_in_an_entry_body(self):
        out = self.run_cmd("search", "-q", "Kibana")
        self.assertIn("EXP-018", out)
        self.assertIn("built Kibana dashboards", out)

    def test_finds_a_fact_that_is_only_in_a_role(self):
        self.assertIn("ROLE-04", self.run_cmd("search", "-q", "team leads"))

    def test_finds_a_skills_row(self):
        self.assertIn("SKL-007", self.run_cmd("search", "-q", "Grafana"))

    def test_finds_a_confirmed_gap(self):
        self.assertIn("GAP-02", self.run_cmd("search", "-q", "incident commander"))

    def test_term_matches_the_start_of_a_longer_word_in_any_case(self):
        self.assertIn("EXP-018", self.run_cmd("search", "-q", "elastic"))

    def test_short_term_matches_whole_words_only(self):
        self.assertIn("EXP-020", self.run_cmd("search", "-q", "AI"))
        self.assertIn("no match anywhere for: Aim", self.run_cmd("search", "-q", "Aim"))

    def test_phrase_tolerates_extra_whitespace(self):
        items = experience.parse("### EXP-001 · x\n- action: ran sprint   planning weekly\n")
        self.assertIn("EXP-001", experience.search(items, ["sprint planning"], 8))

    def test_retired_entries_are_left_out(self):
        out = self.run_cmd("search", "-q", "Kubernetes")
        self.assertNotIn("EXP-019", out)
        self.assertIn("no match anywhere for: Kubernetes", out)

    def test_prose_and_fenced_examples_are_not_items(self):
        out = self.run_cmd("search", "-q", "Terraform")
        self.assertIn("no match anywhere for: Terraform", out)
        self.assertNotIn("EXP-999", out)

    def test_item_matching_the_rarer_term_comes_first(self):
        out = self.run_cmd("search", "-q", "dashboards, Kibana")
        self.assertLess(out.index("EXP-018"), out.index("EXP-020"))

    def test_items_over_the_limit_are_still_named(self):
        out = self.run_cmd("search", "-q", "dashboards, Kibana", "--limit", "1")
        self.assertIn("also matched:", out)
        self.assertIn("EXP-020", out.split("also matched:")[1])

    def test_each_query_gets_its_own_section(self):
        out = self.run_cmd("search", "-q", "Kibana", "-q", "team leads, Scrum")
        self.assertIn("## Kibana", out)
        self.assertIn("## team leads, Scrum", out)
        self.assertIn("no match anywhere for: Scrum", out)

    def test_long_line_is_cut_around_the_match(self):
        items = experience.parse("### EXP-001 · x\n- action: %s Kibana %s\n" % ("a " * 400, "b " * 400))
        out = experience.search(items, ["Kibana"], 8)
        self.assertIn("Kibana", out)
        self.assertLess(len(out), 400)


class GapsAndShowTests(Base):
    def test_gaps_prints_the_do_not_claim_line(self):
        out = self.run_cmd("gaps")
        self.assertIn("- do not claim: incident commander", out)
        self.assertNotIn("EXP-018", out)

    def test_gaps_on_a_collection_without_any(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("# Experience collection\n")
        self.assertIn("no confirmed gaps", self.run_cmd("gaps"))

    def test_show_prints_whole_items_and_nothing_else(self):
        out = self.run_cmd("show", "EXP-018", "ROLE-04")
        self.assertIn("Built observability dashboards.", out)
        self.assertIn("15 team leads", out)
        self.assertNotIn("Aimed to shorten", out)

    def test_show_reports_unknown_and_retired_ids(self):
        out = self.run_cmd("show", "EXP-019", "EXP-555")
        self.assertIn("EXP-019: not found, or retired", out)
        self.assertIn("EXP-555: not found, or retired", out)

    def test_missing_file_is_an_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(experience.main(["gaps", self.path + ".nope"]), 1)


if __name__ == "__main__":
    unittest.main()

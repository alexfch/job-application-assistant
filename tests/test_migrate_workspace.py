"""Tests for scripts/migrate_workspace.py.

Run:  python3 -I tests/test_migrate_workspace.py
"""
import contextlib
import csv
import glob
import importlib.util
import io
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, "..", "scripts", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


migrate = load("migrate_workspace")
pipeline = load("pipeline")

CONFIG = """cv:
  experience_collection_path: experience-collection.md
  absent_experience_path: "absent-experience.md"   # keep this comment
tracking:
  tracker_file: tracker.csv
"""


class MigrateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = tmp.name
        self.put("config.yaml", CONFIG)
        self.put("config.schema.json", "{}")
        self.put("README.md", "# Job application workspace\n\nCreated by the job-application-assistant plugin.\nold\n")
        for name in ("Jane Doe-base-cv.docx", "tailoring-rules.md", "handoff-template.md", "job-market-overview.md",
                     "experience-collection.md", "absent-experience.md", "open-interview-questions.md",
                     "experience/state.yaml", "experience/interviews/session-001.md",
                     "EXPERIENCE FILES/notes.md", "contacts.csv"):
            self.put(name, name)
        self.posting = os.path.join(self.ws, "Acme", "EM")
        self.put("Acme/EM/handoff.md", "---\nurl: https://x/1\nprocessed: 2026-01-01\n---\n")
        pipeline.track_row(os.path.join(self.ws, "tracker.csv"), "https://x/1", {"company": "Acme", "folder": self.posting})
        self.put(".pipeline/run-1/state.json", json.dumps({
            "settings": {"tracker": "tracker.csv", "open_questions": "open-interview-questions.md"},
            "jobs": {"job-001": {"meta": {"company": "Acme", "posting_dir": self.posting,
                                          "handoff_file": os.path.join(self.posting, "handoff.md")}}}}))

    def put(self, relative, text):
        path = os.path.join(self.ws, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def get(self, relative):
        with open(os.path.join(self.ws, relative), encoding="utf-8") as fh:
            return fh.read()

    def exists(self, relative):
        return os.path.exists(os.path.join(self.ws, relative))

    def run_it(self, *flags):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = migrate.main([self.ws, *flags])
        return code, out.getvalue()

    def snapshot(self):
        found = {}
        for root, _, files in os.walk(self.ws):
            for name in files:
                relative = os.path.relpath(os.path.join(root, name), self.ws)
                found[relative] = self.get(relative)
        return found

    def test_preview_changes_nothing(self):
        before = self.snapshot()
        code, out = self.run_it()
        self.assertEqual(code, 0)
        self.assertIn("preview only", out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.exists("personas"))

    def test_apply_produces_the_grouped_layout(self):
        self.assertEqual(self.run_it("--apply")[0], 0)
        for path in ("tailored-resumes/Jane Doe-base-cv.docx", "tailored-resumes/tailoring-rules.md",
                     "tailored-resumes/handoff-template.md", "tailored-resumes/job-market-overview.md",
                     "tailored-resumes/tracker.csv", "tailored-resumes/Acme/EM/handoff.md",
                     "experience-collection/absent-experience.md", "experience-collection/open-interview-questions.md",
                     "experience-collection/engagement/state.yaml",
                     "experience-collection/engagement/interviews/session-001.md", "personas"):
            self.assertTrue(self.exists(path), path)
        self.assertEqual(self.get("experience-collection/experience-evidence.md"), "experience-collection.md")
        for path in ("Acme", "experience", "tracker.csv", "experience-collection.md", "Jane Doe-base-cv.docx"):
            self.assertFalse(self.exists(path), path)

    def test_unrecognised_files_and_folders_stay(self):
        self.put("Notes/ideas/todo.md", "mine")
        self.run_it("--apply")
        for path in ("EXPERIENCE FILES/notes.md", "contacts.csv", "Notes/ideas/todo.md"):
            self.assertTrue(self.exists(path), path)

    def test_config_paths_are_rewritten_and_comments_kept(self):
        self.run_it("--apply")
        text = self.get("config.yaml")
        self.assertIn("experience_collection_path: experience-collection/experience-evidence.md\n", text)
        self.assertIn('absent_experience_path: "experience-collection/absent-experience.md"   # keep this comment', text)
        self.assertIn("tracker_file: tailored-resumes/tracker.csv\n", text)

    def test_custom_configured_path_is_left_alone(self):
        self.put("config.yaml", CONFIG.replace("tracker_file: tracker.csv", "tracker_file: my/applications.csv"))
        self.run_it("--apply")
        self.assertIn("tracker_file: my/applications.csv", self.get("config.yaml"))
        self.assertTrue(self.exists("tracker.csv"))

    def test_stored_posting_paths_follow_the_folders(self):
        self.run_it("--apply")
        new = os.path.join(self.ws, "tailored-resumes", "Acme", "EM")
        with open(os.path.join(self.ws, "tailored-resumes", "tracker.csv"), newline="", encoding="utf-8") as fh:
            self.assertEqual(next(csv.DictReader(fh))["folder"], new)
        state = json.loads(self.get(".pipeline/run-1/state.json"))
        meta = state["jobs"]["job-001"]["meta"]
        self.assertEqual(meta["posting_dir"], new)
        self.assertEqual(meta["handoff_file"], os.path.join(new, "handoff.md"))
        self.assertEqual(meta["company"], "Acme")
        self.assertEqual(state["settings"], {"tracker": "tailored-resumes/tracker.csv",
                                             "open_questions": "experience-collection/open-interview-questions.md"})

    def test_duplicate_detection_sees_migrated_postings(self):
        self.run_it("--apply")
        self.assertEqual([p for p, _ in pipeline.posting_records(self.ws)],
                         [os.path.join(self.ws, "tailored-resumes", "Acme", "EM")])

    def test_rewritten_files_are_backed_up(self):
        self.run_it("--apply")
        [backup] = glob.glob(os.path.join(self.ws, ".pipeline", "migration-backup-*"))
        with open(os.path.join(backup, "config.yaml"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), CONFIG)

    def test_generated_readme_is_refreshed_and_a_users_own_is_not(self):
        self.run_it("--apply")
        self.assertNotIn("\nold\n", self.get("README.md"))
        self.setUp()
        self.put("README.md", "my own notes")
        self.run_it("--apply")
        self.assertEqual(self.get("README.md"), "my own notes")

    def test_second_run_is_a_no_op(self):
        self.run_it("--apply")
        code, out = self.run_it("--apply")
        self.assertEqual(code, 0)
        self.assertIn("up to date", out)

    def test_conflict_stops_everything(self):
        self.put("tailored-resumes/tailoring-rules.md", "already here")
        before = self.snapshot()
        code, out = self.run_it("--apply")
        self.assertEqual(code, 2)
        self.assertIn("tailoring-rules.md", out)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Deterministic tests for scripts/pipeline.py (the scheduler).

Run:  python3 -I tests/test_pipeline.py
These prove the assembly-line behaviour the orchestrator relies on.
"""
import importlib.util
import os
import tempfile
import unittest
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pipeline", os.path.join(HERE, "..", "scripts", "pipeline.py"))
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


def stages_of(picked):
    return [(p["job"], p["stage"]) for p in picked]


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.state = pipeline.init_state(["u1", "u2", "u3"])

    def test_browser_lane_is_serial_and_fifo(self):
        first = pipeline.claim_next(self.state)
        # Only ONE browser task starts even though three jobs are ready.
        self.assertEqual(stages_of(first), [("job-001", "intake")])
        # Nothing else may start until the browser lane frees up.
        self.assertEqual(pipeline.claim_next(self.state), [])

    def test_job2_does_not_wait_for_job1_to_finish(self):
        pipeline.claim_next(self.state)                                   # job-001 intake
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        # job-001 goes straight to company research and keeps the (single) browser lane busy.
        self.assertEqual(stages_of(pipeline.claim_next(self.state)), [("job-001", "company")])
        pipeline.finish_stage(self.state, "job-001", "company", "done")
        # job-001 moves on (llm lane) while job-002 starts intake (browser lane) - in parallel.
        self.assertEqual(stages_of(pipeline.claim_next(self.state)), [("job-001", "job_screen"), ("job-002", "intake")])

    def test_stages_stay_in_order_per_job(self):
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        job = self.state["jobs"]["job-001"]
        self.assertEqual(pipeline.current_stage(job)["id"], "company")
        self.assertEqual(job["stages"][2]["status"], "pending")           # job_screen not started early

    def test_gate_fail_closes_job_and_skips_rest(self):
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "company", "gate_fail", "salary below minimum")
        job = self.state["jobs"]["job-001"]
        self.assertEqual(job["status"], "closed")
        self.assertIn("salary below minimum", job["closed_reason"])
        self.assertTrue(all(s["status"] in ("done", "skipped") for s in job["stages"]))
        # Closed job never gets scheduled again.
        for picked in (pipeline.claim_next(self.state) for _ in range(3)):
            self.assertNotIn("job-001", [p["job"] for p in picked])

    def test_reopen_overrides_gate(self):
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "company", "gate_fail", "layoffs")
        pipeline.reopen_job(self.state, "job-001")
        job = self.state["jobs"]["job-001"]
        self.assertEqual(job["status"], "active")
        self.assertEqual(pipeline.current_stage(job)["id"], "job_screen")

    def test_llm_lane_limit(self):
        state = pipeline.init_state(["a", "b", "c", "d"], lanes={"llm": 2}, stages=["profile"])
        picked = pipeline.claim_next(state)
        self.assertEqual(len(picked), 2)

    def test_needs_input_blocks_until_resolved(self):
        state = pipeline.init_state(["a"], stages=["tailor", "approval#1"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "tailor", "needs_input", "need team size")
        self.assertEqual(pipeline.claim_next(state), [])
        pipeline.resolve_stage(state, "job-001", "tailor")
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "tailor")])

    def test_append_review_loop_and_human_lane(self):
        state = pipeline.init_state(["a"], stages=["review"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "review", "done")
        pipeline.append_stages(state, "job-001", ["tailor#2", "approval#2", "review#2"])
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "tailor#2")])
        pipeline.finish_stage(state, "job-001", "tailor#2", "done")
        picked = pipeline.claim_next(state)
        self.assertEqual(picked[0]["lane"], "human")

    def test_human_lane_is_unbounded_so_approvals_batch(self):
        """Three jobs reaching approval at once must all surface from ONE `next` call -
        a capped human lane would claim only the first and strand the other two as
        invisible `pending`, defeating `approval_mode: batch`."""
        state = pipeline.init_state(["a", "b", "c"], stages=["approval#1"])
        picked = pipeline.claim_next(state)
        self.assertEqual(stages_of(picked), [("job-001", "approval#1"), ("job-002", "approval#1"),
                                             ("job-003", "approval#1")])
        self.assertEqual(pipeline.lane_usage(state), {"human": 3})
        # Resolving them does not require claiming more in between - they were all already claimed.
        for job_id in state["jobs"]:
            pipeline.finish_stage(state, job_id, "approval#1", "done")
        self.assertEqual(pipeline.summarize(state)["idle"], ["job-001", "job-002", "job-003"])

    def test_full_simulation_assembly_line(self):
        """Simulate 4 jobs; browser lane never exceeds 1 and everything finishes."""
        state = pipeline.init_state(["a", "b", "c", "d"])
        seen_parallel = False
        for _ in range(200):
            picked = pipeline.claim_next(state)
            usage = pipeline.lane_usage(state)
            self.assertLessEqual(usage.get("browser", 0), 1)
            self.assertLessEqual(usage.get("llm", 0), 4)
            if usage.get("browser", 0) and usage.get("llm", 0):
                seen_parallel = True
            running = [(j, s["id"]) for j, job in state["jobs"].items() for s in job["stages"] if s["status"] == "running"]
            if not running:
                break
            job_id, stage_id = running[0]          # finish the oldest running task
            result = "gate_fail" if (job_id == "job-003" and stage_id == "company") else "done"
            pipeline.finish_stage(state, job_id, stage_id, result, "red flag" if result == "gate_fail" else "")
        summary = pipeline.summarize(state)
        self.assertEqual(summary["running"], 0)
        self.assertTrue(seen_parallel, "browser and llm lanes should overlap")
        self.assertEqual(state["jobs"]["job-003"]["status"], "closed")
        # Jobs that survived every screening stage wait for the orchestrator (tailor loop / complete).
        self.assertEqual(summary["idle"], ["job-001", "job-002", "job-004"])
        self.assertFalse(summary["all_finished"])
        for job_id in summary["idle"]:
            pipeline.complete_job(state, job_id)
        self.assertTrue(pipeline.summarize(state)["all_finished"])


class RecruiterPhaseTests(unittest.TestCase):
    """The recruiter screen runs as its own stage, before hiring_manager, sharing the
    tailor/approval/review loop shape but its own stage-id prefix and lane wiring."""

    def test_default_order_runs_recruiter_review_before_hiring_manager(self):
        self.assertEqual(pipeline.DEFAULT_STAGES,
                         ["intake", "company", "job_screen", "recruiter_review",
                          "hiring_manager", "profile", "review"])
        self.assertEqual(pipeline.lane_for("recruiter_review"), "llm")
        self.assertEqual(pipeline.lane_for("recruiter_tailor#2"), "llm")
        self.assertEqual(pipeline.lane_for("recruiter_approval#2"), "human")

    def test_recruiter_interview_falls_through_to_hiring_manager_with_no_append(self):
        """INTERVIEW on the recruiter screen needs no `append`: hiring_manager is already
        next in the static stage list."""
        state = pipeline.init_state(["a"], stages=["recruiter_review", "hiring_manager"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "recruiter_review", "done")   # recruiter said INTERVIEW
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "hiring_manager")])

    def test_recruiter_pass_loops_with_its_own_stage_ids_and_human_lane(self):
        """PASS on the recruiter screen appends recruiter_tailor/recruiter_approval/
        recruiter_review#2, exactly like the hiring-manager loop appends tailor/approval/review#2 -
        and recruiter_approval lands in the unbounded human lane, not llm."""
        state = pipeline.init_state(["a"], stages=["recruiter_review"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "recruiter_review", "done")   # recruiter said PASS
        pipeline.append_stages(state, "job-001", ["recruiter_tailor#2", "recruiter_approval#2", "recruiter_review#2"])
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "recruiter_tailor#2")])
        pipeline.finish_stage(state, "job-001", "recruiter_tailor#2", "done")
        picked = pipeline.claim_next(state)
        self.assertEqual(stages_of(picked), [("job-001", "recruiter_approval#2")])
        self.assertEqual(picked[0]["lane"], "human")

    def test_recruiter_pass_loop_runs_before_hiring_manager_in_the_real_default_stages(self):
        """Regression: with the FULL default stage list (hiring_manager/profile/review already
        queued after recruiter_review), appending the recruiter tailoring loop must not let
        hiring_manager jump ahead of it. The single-stage fixture above can't catch this because
        it has nothing queued after recruiter_review to jump ahead."""
        state = pipeline.init_state(["a"])  # DEFAULT_STAGES: intake, company, job_screen,
        # recruiter_review, hiring_manager, profile, review
        for stage_id in ("intake", "company", "job_screen", "recruiter_review"):
            pipeline.claim_next(state)
            pipeline.finish_stage(state, "job-001", stage_id, "done")
        pipeline.append_stages(state, "job-001", ["recruiter_tailor#2", "recruiter_approval#2", "recruiter_review#2"])
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "recruiter_tailor#2")])
        pipeline.finish_stage(state, "job-001", "recruiter_tailor#2", "done")
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "recruiter_approval#2")])
        pipeline.finish_stage(state, "job-001", "recruiter_approval#2", "done")
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "recruiter_review#2")])
        pipeline.finish_stage(state, "job-001", "recruiter_review#2", "done")
        # Only now, after the recruiter loop finishes, may hiring_manager start.
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "hiring_manager")])

    def test_recruiter_and_hiring_manager_approvals_both_batch_in_the_same_human_lane(self):
        """Two jobs, one stuck at a recruiter approval and the other at a hiring-manager
        approval, must both surface from one `next` call - the human lane does not
        distinguish stage-id prefixes."""
        state = pipeline.init_state(["a", "b"], stages=["recruiter_approval#1"])
        state["jobs"]["job-002"]["stages"] = [pipeline.new_stage("approval#1")]
        picked = pipeline.claim_next(state)
        self.assertEqual(stages_of(picked), [("job-001", "recruiter_approval#1"), ("job-002", "approval#1")])
        self.assertEqual(pipeline.lane_usage(state), {"human": 2})


class RecoverAndTrackTests(unittest.TestCase):
    def test_recover_resets_running(self):
        state = pipeline.init_state(["a", "b"])
        pipeline.claim_next(state)
        self.assertEqual(pipeline.recover_running(state), 1)
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "intake")])

    def test_track_upserts_by_url(self):
        import csv, tempfile
        path = os.path.join(tempfile.mkdtemp(), "tracker.csv")
        pipeline.track_row(path, "https://x/1", {"company": "Acme", "outcome": "skipped:job_screen"})
        pipeline.track_row(path, "https://x/2", {"company": "Beta"})
        pipeline.track_row(path, "https://x/1", {"outcome": "ready", "verdict": "INTERVIEW"})
        rows = list(csv.DictReader(open(path, newline="")))
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["company"], rows[0]["outcome"], rows[0]["verdict"]), ("Acme", "ready", "INTERVIEW"))
        with self.assertRaises(SystemExit):
            pipeline.track_row(path, "https://x/3", {"bogus": "1"})


class HandoffAndOverrideTests(unittest.TestCase):
    def test_log_creates_appends_and_updates_status(self):
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "Acme", "handoff.md")
        pipeline.log_entry(path, "Job screen", "pass", title="EM at Acme", url="https://x/1", status="screening")
        pipeline.log_entry(path, "Company screen", "fail: layoffs", status="skipped (company)", outcome="skipped:company")
        text = open(path, encoding="utf-8").read()
        self.assertIn("# Handoff: EM at Acme", text)
        self.assertIn("- **Status:** skipped (company)", text)
        self.assertEqual(text.count("- **Status:**"), 1)
        self.assertLess(text.index("| Job screen"), text.index("| Company screen"))
        self.assertIn("## Application summary", text)

    def test_log_creates_a_file_that_still_carries_duplicate_detection_frontmatter(self):
        """`log` should only ever run on a file `posting-folder` already created, but if that
        invariant is ever violated the file it creates must not silently drop out of
        `posting_records` (no frontmatter -> no url/processed -> never found again)."""
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "Acme", "handoff.md")
        pipeline.log_entry(path, "Job screen", "pass", title="EM at Acme", url="https://x/1",
                           status="screening", outcome="skipped:job_screen")
        record = pipeline.read_frontmatter(path)
        self.assertEqual(record["url"], "https://x/1")
        self.assertEqual(record["outcome"], "skipped:job_screen")
        self.assertEqual(record["processed"], date.today().isoformat())

    def test_skip_rest_then_finalize_anyway(self):
        state = pipeline.init_state(["a"], stages=["review"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "review", "done")
        pipeline.append_stages(state, "job-001", ["tailor#2", "approval#2", "review#2"])
        self.assertEqual(pipeline.skip_rest(state, "job-001"), 3)
        pipeline.append_stages(state, "job-001", ["finalize"])
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "finalize")])


class CompanyDecisionTests(unittest.TestCase):
    def test_flagged_company_blocks_only_that_job_until_user_decides(self):
        state = pipeline.init_state(["a", "b"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "intake", "done")
        pipeline.claim_next(state)                                       # job-001 company (browser)
        pipeline.finish_stage(state, "job-001", "company", "needs_input", "layoffs 2 months ago")
        picked = pipeline.claim_next(state)
        # job-001 is waiting for the user; job-002 is not held up.
        self.assertEqual(stages_of(picked), [("job-002", "intake")])
        self.assertEqual(pipeline.summarize(state)["blocked"][0]["stage"], "company")
        # User chooses to proceed: stage completes, job-001 moves on to the job screen.
        pipeline.finish_stage(state, "job-001", "company", "done", "user chose to proceed")
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "job_screen")])

    def test_user_skip_closes_job(self):
        state = pipeline.init_state(["a"])
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "intake", "done")
        pipeline.claim_next(state)
        pipeline.finish_stage(state, "job-001", "company", "needs_input", "red flags")
        pipeline.finish_stage(state, "job-001", "company", "gate_fail", "user decision: skip")
        self.assertEqual(state["jobs"]["job-001"]["status"], "closed")
        self.assertEqual(pipeline.claim_next(state), [])


class DuplicateAndFolderTests(unittest.TestCase):
    JD = "Lead a team of eight engineers. Own delivery, hiring and quality. " * 30

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = self.tmp.name
        self.src = os.path.join(self.ws, ".pipeline", "job-001")
        os.makedirs(self.src)

    def tearDown(self):
        self.tmp.cleanup()

    def stage(self, text):
        with open(os.path.join(self.src, "job-description.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        with open(os.path.join(self.src, "posting.md"), "w", encoding="utf-8") as fh:
            fh.write("---\ncompany: Acme\n---\n")

    def make(self, text=None, url="https://x/jobs/1", today=None):
        self.stage(text or self.JD)
        return pipeline.posting_folder(self.ws, "Acme: Corp?", "Engineering Manager", url, self.src, 60, today)

    def age(self, folder, days):
        path = os.path.join(folder, "handoff.md")
        text = open(path, encoding="utf-8").read()
        text = pipeline.set_frontmatter_value(text, "processed", (date.today() - timedelta(days=days)).isoformat())
        open(path, "w", encoding="utf-8").write(text)

    def test_first_posting_gets_nested_folder_with_record(self):
        res = self.make()
        self.assertFalse(res["duplicate"])
        self.assertTrue(res["dir"].endswith(os.path.join("Acme Corp", "Engineering Manager")))
        for name in ("handoff.md", "posting.md", "job-description.md"):
            self.assertTrue(os.path.exists(os.path.join(res["dir"], name)))
        record = pipeline.read_frontmatter(res["handoff_file"])
        self.assertEqual(record["outcome"], "in-progress")
        self.assertEqual(record["processed"], date.today().isoformat())

    def test_same_content_within_window_is_duplicate(self):
        first = self.make()
        again = self.make(text=self.JD.replace("eight", "eight "))  # whitespace-only change
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["folder"], first["dir"])

    def test_slightly_edited_content_is_still_duplicate_but_real_change_is_not(self):
        self.make()
        near = self.make(text=self.JD + " Apply now.")
        self.assertTrue(near["duplicate"])
        other = self.make(text="Completely different role about data platforms and reliability. " * 40)
        self.assertFalse(other["duplicate"])
        self.assertTrue(other["dir"].endswith("Engineering Manager 2"))

    def test_same_content_after_window_is_processed_again_with_index(self):
        first = self.make()
        self.age(first["dir"], 61)
        again = self.make()
        self.assertFalse(again["duplicate"])
        self.assertTrue(again["dir"].endswith("Engineering Manager 2"))
        third = self.make(text="Different text for a different team entirely. " * 40)
        self.assertTrue(third["dir"].endswith("Engineering Manager 3"))

    def test_url_check_before_any_page_is_opened(self):
        first = self.make(url="https://x/jobs/9")
        self.assertTrue(pipeline.check_url(self.ws, "https://x/jobs/9")["duplicate"])
        self.assertFalse(pipeline.check_url(self.ws, "https://x/jobs/10")["duplicate"])
        self.age(first["dir"], 90)
        self.assertFalse(pipeline.check_url(self.ws, "https://x/jobs/9")["duplicate"])

    def test_outcome_is_updated_in_the_record(self):
        res = self.make()
        pipeline.log_entry(res["handoff_file"], "company screen", "skipped", status="skipped: company", outcome="skipped:company")
        self.assertEqual(pipeline.read_frontmatter(res["handoff_file"])["outcome"], "skipped:company")
        again = self.make()
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["outcome"], "skipped:company")


if __name__ == "__main__":
    unittest.main(verbosity=2)

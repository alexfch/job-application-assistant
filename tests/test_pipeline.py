"""Deterministic tests for scripts/pipeline.py (the scheduler).

Run:  python3 -I tests/test_pipeline.py
These prove the assembly-line behaviour the orchestrator relies on.
"""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from unittest import mock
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

    def to_company(self):
        """Take job-001 through intake and the job screen, and claim its company stage."""
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "job_screen", "done")
        pipeline.claim_next(self.state)

    def test_job2_does_not_wait_for_job1_to_finish(self):
        pipeline.claim_next(self.state)                                   # job-001 intake
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        # job-001 moves to its job screen (llm lane) while job-002 starts intake (browser lane).
        self.assertEqual(stages_of(pipeline.claim_next(self.state)), [("job-001", "job_screen"), ("job-002", "intake")])

    def test_stages_stay_in_order_per_job(self):
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        job = self.state["jobs"]["job-001"]
        self.assertEqual(pipeline.current_stage(job)["id"], "job_screen")
        self.assertEqual(job["stages"][2]["status"], "pending")           # company not started early

    def test_gate_fail_closes_job_and_skips_rest(self):
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "intake", "done")
        pipeline.claim_next(self.state)
        pipeline.finish_stage(self.state, "job-001", "job_screen", "gate_fail", "salary below minimum")
        job = self.state["jobs"]["job-001"]
        self.assertEqual(job["status"], "closed")
        self.assertIn("salary below minimum", job["closed_reason"])
        self.assertTrue(all(s["status"] in ("done", "skipped") for s in job["stages"]))
        # Closed job never gets scheduled again.
        for picked in (pipeline.claim_next(self.state) for _ in range(3)):
            self.assertNotIn("job-001", [p["job"] for p in picked])

    def test_reopen_overrides_gate(self):
        self.to_company()
        pipeline.finish_stage(self.state, "job-001", "company", "gate_fail", "layoffs")
        pipeline.reopen_job(self.state, "job-001")
        job = self.state["jobs"]["job-001"]
        self.assertEqual(job["status"], "active")
        self.assertEqual(pipeline.current_stage(job)["id"], "recruiter_review")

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
                         ["intake", "job_screen", "company", "recruiter_review",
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
        state = pipeline.init_state(["a"])  # DEFAULT_STAGES: intake, job_screen, company,
        # recruiter_review, hiring_manager, profile, review
        for stage_id in ("intake", "job_screen", "company", "recruiter_review"):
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
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = tmp.name

    def test_log_appends_and_updates_status(self):
        path = pipeline.posting_folder(self.ws, "Acme", "EM", "https://x/1", self.ws)["handoff_file"]
        pipeline.log_entry(path, "Job screen", "pass", status="screening")
        pipeline.log_entry(path, "Company screen", "fail: layoffs", status="skipped (company)", outcome="skipped:company")
        text = open(path, encoding="utf-8").read()
        self.assertIn("# Handoff: EM at Acme", text)
        self.assertIn("- **Status:** skipped (company)", text)
        self.assertEqual(text.count("- **Status:**"), 1)
        self.assertLess(text.index("| Job screen"), text.index("| Company screen"))
        self.assertIn("## Application summary", text)

    def test_log_refuses_to_create_a_file(self):
        """A wrong --file (e.g. <workspace>/handoff.md) must fail, not leave a stray handoff behind."""
        path = os.path.join(self.ws, "handoff.md")
        with self.assertRaises(SystemExit) as caught:
            pipeline.log_entry(path, "Company decision", "proceed", status="company cleared")
        self.assertIn("handoff file not found", str(caught.exception))
        self.assertFalse(os.path.exists(path))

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
        pipeline.claim_next(state)                                       # job-001 job_screen, job-002 intake
        pipeline.finish_stage(state, "job-001", "job_screen", "done")
        pipeline.finish_stage(state, "job-002", "intake", "done")
        pipeline.claim_next(state)                                       # job-001 company, job-002 job_screen
        pipeline.finish_stage(state, "job-001", "company", "needs_input", "layoffs 2 months ago")
        pipeline.finish_stage(state, "job-002", "job_screen", "done")
        # job-001 is waiting for the user; job-002 is not held up.
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-002", "company")])
        self.assertEqual(pipeline.summarize(state)["blocked"][0]["stage"], "company")
        # User chooses to proceed: stage completes, job-001 moves on to the recruiter screen.
        pipeline.finish_stage(state, "job-001", "company", "done", "user chose to proceed")
        self.assertEqual(stages_of(pipeline.claim_next(state)), [("job-001", "recruiter_review")])

    def test_user_skip_closes_job(self):
        state = pipeline.init_state(["a"])
        for stage_id in ("intake", "job_screen"):
            pipeline.claim_next(state)
            pipeline.finish_stage(state, "job-001", stage_id, "done")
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
        self.assertEqual(res["dir"], os.path.join(self.ws, "tailored-resumes", "Acme Corp", "Engineering Manager"))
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

    def make_legacy(self):
        """A posting folder where versions before 0.7.0 put it: <workspace>/<company>/<position>/."""
        first = self.make()
        legacy = os.path.join(self.ws, "Acme Corp")
        os.rename(os.path.join(self.ws, "tailored-resumes", "Acme Corp"), legacy)
        return os.path.join(legacy, os.path.basename(first["dir"]))

    def test_unmigrated_posting_in_the_workspace_root_still_counts(self):
        folder = self.make_legacy()
        self.assertEqual(pipeline.check_url(self.ws, "https://x/jobs/1")["folder"], folder)
        again = self.make()
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["folder"], folder)

    def test_name_taken_by_an_unmigrated_posting_is_not_reused(self):
        self.make_legacy()
        other = self.make(text="Completely different role about data platforms and reliability. " * 40)
        self.assertEqual(other["dir"], os.path.join(self.ws, "tailored-resumes", "Acme Corp", "Engineering Manager 2"))

    def test_outcome_is_updated_in_the_record(self):
        res = self.make()
        pipeline.log_entry(res["handoff_file"], "company screen", "skipped", status="skipped: company", outcome="skipped:company")
        self.assertEqual(pipeline.read_frontmatter(res["handoff_file"])["outcome"], "skipped:company")
        again = self.make()
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["outcome"], "skipped:company")


def result_block(job, stage, status="done", gate="n/a", extra="", summary="ok", tail=""):
    return "RESULT\njob_id: %s\nstage: %s\nstatus: %s\ngate: %s\nsummary: %s\nartifact: x\nextra: %s\n%s\n" % (
        job, stage, status, gate, summary, extra, tail)


class AdvanceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = tmp.name
        run = os.path.join(self.ws, ".pipeline", "run")
        os.makedirs(os.path.join(run, "job-001"))
        with open(os.path.join(run, "job-001", "job-description.md"), "w") as fh:
            fh.write("Lead the payments team.")
        self.path = os.path.join(run, "state.json")
        self.state = pipeline.init_state(["https://x/1"])
        self.settings = {**pipeline.SETTING_DEFAULTS, "workspace": self.ws}
        pipeline.claim_next(self.state)

    def step(self, *args, hold=(), **kwargs):
        return pipeline.advance(self.state, self.path, result_block("job-001", *args, **kwargs), self.settings, hold)

    def intake(self, **kwargs):
        return self.step("intake", extra="company=Acme; position=EM; Payments; posting_status=open", **kwargs)

    def to_recruiter(self):
        self.intake()
        self.step("job_screen", gate="pass")
        return self.step("company", gate="pass")

    def to_review(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=INTERVIEW; round=1")
        self.step("hiring_manager", extra="persona_id=cto; persona_file=/p/cto.md; hm_title=CTO; confidence=inferred; persona_gap=none")
        return self.step("profile")

    def job(self):
        return self.state["jobs"]["job-001"]

    def read(self, *parts):
        with open(os.path.join(self.ws, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_parser_keeps_semicolons_inside_values_and_reads_questions(self):
        text = "chatter\n```\n" + result_block("job-001", "tailor", extra="flags=a; b; pages=2",
               tail="questions:\n1. Team size? | concern=2 | evidence_needed=headcount | by year\n2. Budget?") + "```\n"
        [parsed] = pipeline.parse_results(text)
        self.assertEqual(parsed["extra"], {"flags": "a; b", "pages": "2"})
        self.assertEqual(parsed["questions"], [
            {"question": "Team size?", "concern": "2", "evidence_needed": "headcount | by year"}, {"question": "Budget?"}])

    def test_intake_creates_folder_stores_meta_and_claims_company(self):
        out = self.intake(gate="pass")
        meta = self.job()["meta"]
        self.assertEqual(meta["position"], "EM; Payments")
        self.assertTrue(os.path.exists(meta["handoff_file"]))
        self.assertEqual([t["stage"] for t in out["start"]], ["job_screen"])

    def test_duplicate_intake_closes_the_job(self):
        pipeline.posting_folder(self.ws, "Acme", "EM; Payments", "https://x/0",
                                os.path.join(self.ws, ".pipeline", "run", "job-001"))
        out = self.intake(gate="pass")
        self.assertIn("duplicate of", self.job()["closed_reason"])
        self.assertTrue(out["all_finished"])

    def test_closed_posting_is_skipped_logged_and_tracked(self):
        self.intake(gate="fail", summary="posting closed")
        self.assertEqual(self.job()["status"], "closed")
        self.assertIn("outcome: skipped:intake", self.read("tailored-resumes", "Acme", "EM; Payments", "handoff.md"))
        self.assertIn("skipped:intake", self.read("tailored-resumes", "tracker.csv"))

    def test_company_flag_and_fail_wait_for_the_user(self):
        for gate in ("flag", "fail"):
            with self.subTest(gate=gate):
                self.setUp()
                self.intake()
                self.step("job_screen", gate="pass")
                out = self.step("company", gate=gate, extra="blocklisted=false; flags=layoffs; churn")
                self.assertEqual(out["attention"][0]["kind"], "company_decision")
                self.assertEqual(out["start"], [])
                self.assertEqual(pipeline.current_stage(self.job())["status"], "blocked")
                self.assertEqual(self.job()["meta"]["flags"], "layoffs; churn")

    def test_blocklisted_company_closes_without_asking(self):
        self.intake()
        self.step("job_screen", gate="pass")
        out = self.step("company", gate="fail", extra="blocklisted=true")
        self.assertNotIn("attention", out)
        self.assertEqual(self.job()["status"], "closed")

    def test_job_screen_flag_continues_to_company_research(self):
        self.intake()
        out = self.step("job_screen", gate="flag", extra="flags=no salary")
        self.assertEqual(out["start"][0]["stage"], "company")
        self.assertEqual(self.job()["meta"]["flags"], "no salary")

    def test_job_screen_fail_closes_before_any_company_research(self):
        self.intake()
        out = self.step("job_screen", gate="fail")
        self.assertEqual(out["start"], [])
        company = pipeline.find_stage(self.job(), "company")
        self.assertEqual(company["status"], "skipped")
        self.assertNotIn("started", company)

    def combined(self, gate, extra="", summary="screened", intake_gate="pass"):
        text = (result_block("job-001", "intake", gate=intake_gate, extra="company=Acme; position=EM") +
                result_block("job-001", "job_screen", gate=gate, extra=extra, summary=summary))
        return pipeline.advance(self.state, self.path, text, self.settings)

    def test_intake_is_given_the_screening_rules(self):
        [task] = pipeline.claim_next(pipeline.init_state(["https://x/1"]))
        self.assertEqual(task["screening_rules"], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents", "job-screener.md"))
        self.assertTrue(os.path.isfile(task["screening_rules"]))

    def test_intake_gets_no_screening_rules_when_the_job_screen_is_off(self):
        [task] = pipeline.claim_next(pipeline.init_state(["https://x/1"], stages=["intake", "company"]))
        self.assertNotIn("screening_rules", task)

    def test_intake_and_screen_in_one_reply_go_straight_to_company_research(self):
        out = self.combined("pass")
        self.assertEqual([t["stage"] for t in out["start"]], ["company"])
        self.assertEqual(pipeline.find_stage(self.job(), "job_screen")["result"], "done")

    def test_intake_and_failing_screen_in_one_reply_close_the_job(self):
        out = self.combined("fail", summary="US full-time only")
        self.assertTrue(out["all_finished"])
        self.assertEqual(self.job()["closed_reason"], "job_screen: US full-time only")
        self.assertIn("outcome: skipped:job_screen", self.read("tailored-resumes", "Acme", "EM", "handoff.md"))
        self.assertIn("skipped:job_screen", self.read("tailored-resumes", "tracker.csv"))

    def test_screen_flags_from_a_combined_reply_are_kept(self):
        self.combined("flag", extra="flags=no salary")
        self.assertEqual(self.job()["meta"]["flags"], "no salary")

    def test_screening_summary_written_by_intake_reaches_the_posting_folder(self):
        with open(os.path.join(self.ws, ".pipeline", "run", "job-001", "job-screening-summary.md"), "w") as fh:
            fh.write("pass: title and location fit")
        self.combined("pass")
        self.assertEqual(self.read("tailored-resumes", "Acme", "EM", "job-screening-summary.md"), "pass: title and location fit")

    def test_intake_reply_without_a_screen_block_falls_back_to_the_screener_agent(self):
        out = self.intake(gate="pass")
        self.assertEqual([t["stage"] for t in out["start"]], ["job_screen"])
        self.assertEqual(pipeline.find_stage(self.job(), "job_screen")["status"], "running")

    def test_screen_block_is_ignored_when_intake_closed_the_posting(self):
        self.combined("pass", intake_gate="fail")
        self.assertTrue(self.job()["closed_reason"].startswith("intake:"))
        self.assertNotEqual(pipeline.find_stage(self.job(), "job_screen")["result"], "done")

    def test_screen_block_is_ignored_for_a_duplicate(self):
        pipeline.posting_folder(self.ws, "Acme", "EM", "https://x/0", os.path.join(self.ws, ".pipeline", "run", "job-001"))
        self.combined("pass")
        self.assertIn("duplicate of", self.job()["closed_reason"])

    def test_company_flags_are_added_to_job_screen_flags(self):
        self.intake()
        self.step("job_screen", gate="flag", extra="flags=no salary")
        self.step("company", gate="flag", extra="blocklisted=false; flags=layoffs")
        self.assertEqual(self.job()["meta"]["flags"], "no salary; layoffs")

    def test_recruiter_interview_continues_to_hiring_manager(self):
        self.to_recruiter()
        out = self.step("recruiter_review", extra="verdict=INTERVIEW; round=1")
        self.assertEqual(out["start"][0]["stage"], "hiring_manager")
        self.assertEqual(self.job()["meta"]["rounds"], "1")

    def test_recruiter_pass_appends_a_loop_and_claims_the_tailor(self):
        self.to_recruiter()
        out = self.step("recruiter_review", extra="verdict=PASS; round=1")
        self.assertEqual(out["start"][0]["stage"], "recruiter_tailor#2")
        ids = [s["id"] for s in self.job()["stages"]]
        at = ids.index("recruiter_tailor#2")
        self.assertEqual(ids[at:at + 4], ["recruiter_tailor#2", "recruiter_approval#2", "recruiter_review#2", "hiring_manager"])

    def test_generic_stage_name_resolves_to_the_running_prefixed_stage(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        out = self.step("tailor")
        self.assertIn("recruiter_tailor#2: done", out["recorded"][0])
        self.assertEqual(out["start"][0]["stage"], "recruiter_approval#2")

    def test_repeated_notification_is_a_no_op(self):
        self.intake()
        before = [dict(s) for s in self.job()["stages"]]
        out = self.intake()
        self.assertIn("nothing recorded", out["recorded"][0])
        self.assertEqual(before, self.job()["stages"])

    def test_claimed_approvals_are_not_reported_as_running_agents(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        out = self.step("tailor")
        self.assertEqual(out["agents_running"], 0)
        self.assertEqual(out["approvals"], [{"job": "job-001", "stage": "recruiter_approval#2"}])

    def test_agent_result_never_completes_a_human_stage(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        self.step("tailor")
        out = self.step("recruiter_approval")
        self.assertIn("nothing recorded", out["recorded"][0])

    def test_pass_at_max_rounds_waits_for_the_user(self):
        self.settings["max_rounds"] = 1
        self.to_recruiter()
        out = self.step("recruiter_review", extra="verdict=PASS")
        self.assertEqual(out["attention"][0]["kind"], "review_decision")
        self.assertNotIn("recruiter_tailor#2", [s["id"] for s in self.job()["stages"]])

    def test_hold_stops_a_loop_before_max_rounds(self):
        self.to_recruiter()
        out = self.step("recruiter_review", extra="verdict=PASS", hold=("job-001",))
        self.assertEqual(out["attention"][0]["kind"], "review_decision")

    def test_hiring_manager_meta_and_round_numbering(self):
        self.to_review()
        self.assertEqual(self.job()["meta"]["hm_confidence"], "inferred")
        out = self.step("review", extra="verdict=PASS")
        self.assertEqual(self.job()["meta"]["rounds"], "2")
        self.assertEqual(out["start"][0]["stage"], "tailor#3")

    def test_questions_are_queued_with_increasing_ids(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        path = os.path.join(self.ws, "experience-collection", "open-interview-questions.md")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as fh:
            fh.write("# Open\n\n### OQ-041 · queued 2026-01-01\n- question: old\n")
        self.step("tailor", tail="questions:\n1. Team size? | concern=1 | evidence_needed=headcount\n2. Budget? | concern=2 | evidence_needed=amount")
        text = self.read("experience-collection", "open-interview-questions.md")
        self.assertIn("### OQ-042", text)
        self.assertIn("### OQ-043", text)
        self.assertIn("- source: job-001 (Acme · EM; Payments)", text)
        self.assertIn("- evidence_needed: amount", text)

    def test_questions_are_queued_with_their_search_proof(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        self.step("tailor", tail="questions:\n"
                  "1. Sprint planning at Beta too? | concern=1 | evidence_needed=cadence | verdict=partial"
                  " | searched=sprint planning, Scrum | checked=EXP-033, EXP-012\n"
                  "2. Budget? | concern=2 | evidence_needed=amount")
        text = self.read("experience-collection", "open-interview-questions.md")
        first, second = text.split("- question: Sprint planning at Beta too?")[1].split("- question: Budget?")
        self.assertIn("- evidence_needed: cadence\n- verdict: partial\n- searched: sprint planning, Scrum\n"
                      "- checked: EXP-033, EXP-012", first)
        self.assertNotIn("- searched:", second)

    def test_missing_questions_file_is_created_from_the_template(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS")
        self.step("tailor", tail="questions:\n1. Team size? | evidence_needed=headcount")
        text = self.read("experience-collection", "open-interview-questions.md")
        self.assertIn("# Open interview questions", text)
        self.assertNotIn("(none yet)", text)

    def test_interview_to_finalize_to_ready(self):
        self.to_review()
        out = self.step("review", extra="verdict=INTERVIEW")
        self.assertEqual(out["start"][0]["stage"], "finalize")
        out = self.step("finalize")
        self.assertEqual(out["attention"][0]["kind"], "ready")
        self.assertTrue(out["all_finished"])
        self.assertIn("outcome: ready\n", self.read("tailored-resumes", "Acme", "EM; Payments", "handoff.md"))
        self.assertIn("INTERVIEW", self.read("tailored-resumes", "tracker.csv"))

    def test_finalize_without_a_hiring_manager_interview_is_an_override(self):
        self.to_recruiter()
        self.step("recruiter_review", extra="verdict=PASS", hold=("job-001",))
        pipeline.skip_rest(self.state, "job-001")
        pipeline.append_stages(self.state, "job-001", ["finalize"])
        pipeline.claim_next(self.state)
        self.step("finalize")
        self.assertIn("ready-override", self.read("tailored-resumes", "tracker.csv"))

    def test_error_retries_once_then_asks(self):
        out = self.step("intake", status="error", summary="page timed out")
        self.assertIn("retrying once", out["recorded"][0])
        self.assertEqual(out["start"][0]["stage"], "intake")
        out = self.step("intake", status="error", summary="page timed out")
        self.assertEqual(out["attention"][0]["kind"], "error")

    def test_login_wall_asks_or_skips_per_setting(self):
        out = self.step("intake", status="error", summary="login_wall")
        self.assertEqual(out["attention"][0]["kind"], "browser_wall")
        self.setUp()
        self.settings["on_wall"] = "skip_job"
        self.step("intake", status="error", summary="captcha")
        self.assertEqual(self.job()["status"], "closed")

    def test_unreadable_verdict_is_rejected_before_anything_changes(self):
        self.to_recruiter()
        with self.assertRaises(SystemExit):
            self.step("recruiter_review", extra="round=1")
        self.assertEqual(pipeline.current_stage(self.job())["status"], "running")

    def test_cli_stores_settings_at_init_and_reads_stdin(self):
        path = os.path.join(self.ws, ".pipeline", "run", "cli.json")
        with contextlib.redirect_stdout(io.StringIO()):
            pipeline.main(["init", "--state", path, "--urls", "https://x/1", "--workspace", self.ws, "--max-rounds", "5"])
            pipeline.main(["next", "--state", path])
        out = io.StringIO()
        block = result_block("job-001", "intake", gate="pass", extra="company=Acme; position=EM")
        with mock.patch("sys.stdin", io.StringIO(block)), contextlib.redirect_stdout(out):
            pipeline.main(["advance", "--state", path])
        self.assertEqual(json.loads(out.getvalue())["start"][0]["stage"], "job_screen")
        self.assertEqual(pipeline.load(path)["settings"]["max_rounds"], 5)


class BrowserAgentToolAllowlistTests(unittest.TestCase):
    """Without an allowlist these agents inherit every session tool, including other plugins' browsers."""

    def frontmatter(self, name):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "agents", name + ".md"), encoding="utf-8") as fh:
            return fh.read().split("\n---\n")[0]

    def test_browser_agents_only_see_supported_browser_servers(self):
        allowed = ("mcp__plugin_job-application-assistant_job-browser__", "mcp__claude-in-chrome__", "mcp__Claude_Browser__")
        for name in ("posting-intake", "company-screener"):
            with self.subTest(agent=name):
                head = self.frontmatter(name)
                self.assertNotIn("disallowedTools", head)
                tools = [l[4:] for l in head.split("\ntools:\n")[1].splitlines() if l.startswith("  - ")]
                self.assertIn("ToolSearch", tools)
                self.assertNotIn("Bash", tools)
                for tool in tools:
                    if tool.startswith("mcp__"):
                        self.assertTrue(tool.startswith(allowed), tool)


if __name__ == "__main__":
    unittest.main(verbosity=2)

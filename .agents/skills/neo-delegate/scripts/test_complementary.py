"""Offline Complementary mode checks. The batch test uses the caller's disk Scratch."""
from collections import Counter
from contextlib import nullcontext, redirect_stderr
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complementary
import dispatch as api


class ComplementaryTests(unittest.TestCase):
    def setUp(self):
        self.jobs = [{"id": name, "assignment": "Check " + name, "context": "marker/" + name}
                     for name in ("source", "spec", "boundary")]
        self.request = dict(goal="Check cutoff", context="release 3", jobs=self.jobs)

    def test_private_briefs(self):
        briefs = complementary.prepare(api, self.request)
        for job, brief in briefs.items():
            self.assertEqual(brief["shared"], "release 3")
            self.assertEqual(brief["context"], "marker/" + job)
            self.assertNotIn("jobs", brief)

    def test_same_question_on_different_evidence(self):
        jobs = [dict(j, assignment="What cutoff applies?") for j in self.jobs]
        briefs = complementary.prepare(api, dict(self.request, jobs=jobs))
        self.assertEqual(len({b["context"] for b in briefs.values()}), 3)

    def test_reject_ambiguous_requests(self):
        a, b, _ = self.jobs
        for jobs in ([a], [a, dict(b, id=" source ")], [a, dict(a, id="other")],
                     [a, dict(b, context=[])], [a, dict(b, unexpected=True)], [a, "string"]):
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                complementary.prepare(api, dict(self.request, jobs=jobs))
        with self.assertRaises(ValueError):
            complementary.prepare(api, dict(self.request, secrets="extra"))

    @unittest.skipUnless(os.environ.get("AGS_LAB_SCRATCH"), "Set AGS_LAB_SCRATCH for receipt tests")
    def test_partial_resume_and_live_revalidation(self):
        scratch = api.resolve_scratch(Path(os.environ["AGS_LAB_SCRATCH"]))
        store = Path(tempfile.mkdtemp(dir=scratch)) / "delegate"
        self.enterContext(patch.object(api, "STORE", store))
        self.enterContext(patch.object(api, "check_ignored"))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE session_v2(id,parent_id,agent,idle_outcome,directory,title);
            CREATE TABLE session_message(id,session_id,type,seq,data);
            CREATE TABLE session_part(session_id,message_id,type,ordinal,data);
        """)
        calls, prompts = Counter(), {}

        def worker(env, phase, prompt):
            brief = json.loads(prompt.rsplit("\n\n", 1)[-1])
            job = brief["assignment"].split()[1]
            calls[job] += 1
            if job == "spec" and calls[job] == 1:
                raise RuntimeError("simulated interruption")
            prompts[job] = prompt
            return dict(answer="answer/" + job, session=job, children=[], model=api.MODEL)

        def persist(sid):
            db.execute("INSERT INTO session_v2 VALUES(?,NULL,'build','succeeded',?,?)",
                       (sid, str(Path.cwd()), "AGS delegate / complementary"))
            db.execute("INSERT INTO session_message VALUES(?,?,'user',1,?)",
                       (sid+"0", sid, json.dumps(dict(text=prompts[sid]))))
            db.execute("INSERT INTO session_message VALUES(?,?,'assistant',2,?)",
                       (sid+"1", sid, json.dumps(dict(model=api.ROUTE, finish="stop"))))
            db.execute("INSERT INTO session_part VALUES(?,?,'text',0,?)",
                       (sid, sid+"1", json.dumps(dict(text="answer/" + sid))))

        events = io.StringIO()
        with patch.object(api, "environment", return_value=({}, "contract")), \
                patch.object(api, "preflight") as preflight, \
                patch.object(api, "run_session", side_effect=worker), \
                patch.object(api, "database", side_effect=lambda env: nullcontext(db)), \
                redirect_stderr(events):
            with self.assertRaisesRegex(ValueError, "simulated interruption"):
                complementary.execute(api, scratch, self.request)
            key = json.loads(events.getvalue().splitlines()[0])["receipt"]
            self.assertTrue((store / f"delegate-{key}.json").is_file())
            self.assertFalse((scratch / f"delegate-{key}.json").exists())
            scratch = Path(tempfile.mkdtemp(dir=scratch))
            resume = dict(self.request, receipt=key)
            for sid in ("source", "boundary"):
                persist(sid)
            with self.assertRaisesRegex(ValueError, "Changed brief"):
                complementary.execute(api, scratch, dict(resume, context="new release"))
            result = complementary.execute(api, scratch, resume)
            self.assertEqual(calls, {"source": 1, "boundary": 1, "spec": 2})
            self.assertEqual([r["reused"] for r in result["reports"]], [True, False, True])
            for name, prompt in prompts.items():
                for other in prompts:
                    self.assertEqual("marker/" + other in prompt, name == other)
            persist("spec")
            replay = complementary.execute(api, scratch, resume)
            self.assertTrue(all(x["reused"] for x in replay["reports"]))
            self.assertEqual(preflight.call_count, 2)
            db.execute("UPDATE session_part SET data=? WHERE session_id='spec'",
                       (json.dumps(dict(text="altered")),))
            with self.assertRaisesRegex(ValueError, "Changed or missing worker answer"):
                complementary.execute(api, scratch, resume)
            db.execute("UPDATE session_message SET data=? WHERE id='source1'",
                       (json.dumps(dict(model=dict(api.ROUTE, providerID="wrong"), finish="stop")),))
            with self.assertRaisesRegex(ValueError, "wrong provider"):
                complementary.execute(api, scratch, resume)
            self.assertEqual(sum(calls.values()), 4)


if __name__ == "__main__":
    unittest.main()

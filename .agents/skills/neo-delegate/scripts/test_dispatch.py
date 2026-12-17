"""Offline tests. No network, provider, checkout changes or actual Git writes."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispatch as api
import managed

TEST = "python3 -B -m unittest example"
KEY = "1" * 32


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE session_v2(id,parent_id,agent,idle_outcome,directory,title);
            CREATE TABLE session_message(id,session_id,type,seq,data);
            CREATE TABLE session_part(session_id,message_id,type,ordinal,data);
        """)

    def session(self, sid, phase="managed", parent=None, model=api.ROUTE):
        self.db.execute("INSERT INTO session_v2 VALUES(?,?,?,?,?,?)",
                        (sid, parent, "general" if parent else "build", "succeeded",
                         str(Path.cwd()), "AGS delegate / "+phase))
        body = dict(goal="fix", assignment=sid, turn=KEY, commands=[TEST])
        text = (managed.RULES if phase == "managed" else api.RULES)+"\n\n"+json.dumps(body)
        self.db.execute("INSERT INTO session_message VALUES(?,?,?,?,?)",
                        (sid+"0", sid, "user", 1, json.dumps(dict(text=text))))
        self.db.execute("INSERT INTO session_message VALUES(?,?,?,?,?)",
                        (sid+"1", sid, "assistant", 2, json.dumps(dict(model=model, finish="stop"))))
        return text

    def test_environment_managed_rule(self):
        rule = {"action": "edit", "resource": "notes.txt", "effect": "allow"}
        with patch.object(Path, "cwd", return_value=api.NEO), \
             patch.object(api.lab, "runtime_environment", return_value={}), \
             patch.object(api.subprocess, "check_output", return_value=str(api.NEO)):
            env, _ = api.environment(Path("scratch"), True, [rule])
        policy = json.loads(env["OPENCODE_CONFIG_CONTENT"])
        self.assertIn(rule, policy["agents"]["build"]["permissions"])
        self.assertEqual(policy["agents"]["general"]["permissions"], [api.DENY])
        for name, agent in policy["agents"].items():
            if name != "build":
                self.assertNotIn(rule, agent["permissions"])
        with patch.object(Path, "cwd", return_value=api.NEO), \
             patch.object(api.lab, "runtime_environment", return_value={}), \
             patch.object(api.subprocess, "check_output", return_value=str(api.NEO)), \
             self.assertRaises(ValueError):
            api.environment(Path("scratch"), True, [rule], shared_review=True)
        with patch.object(Path, "cwd", return_value=api.ROOT), \
             patch.object(api.lab, "runtime_environment", return_value={}), \
             patch.object(api.subprocess, "check_output", return_value=str(api.NEO)), \
             self.assertRaises(ValueError):
            api.environment(Path("scratch"), True, [rule])
        with patch.object(Path, "cwd", return_value=api.NEO), \
             patch.object(api.lab, "runtime_environment", return_value={}), \
             patch.object(api.subprocess, "check_output", return_value=str(api.NEO)), \
             patch.object(Path, "is_symlink", return_value=True), \
             self.assertRaises(ValueError):
            api.environment(Path("scratch"), True, [rule])

    def test_neo_text_only(self):
        neo = api.ROOT.parent / "Neo3000"
        cases = Path(api.__file__).parents[1] / "fixtures/neo.json"
        with patch.object(Path, "is_dir", return_value=True), \
             patch.object(Path, "is_file", return_value=True), \
             patch.object(Path, "is_symlink", return_value=False) as link:
            for phase, work, ok in json.loads(cases.read_text()):
                self.assertEqual(api.neo_regular(neo, neo, phase, work, (), False), ok)
            for cwd, top, grants in [(neo/"sub", neo, ()), (neo, api.ROOT, ()),
                                     (neo, neo, [api.HELP]), (neo.parent, neo.parent, ())]:
                self.assertFalse(api.neo_regular(cwd, top, "work", True, grants, False))
            link.return_value = True
            self.assertFalse(api.neo_regular(neo, neo, "explore", False, (), False))

    def test_regular_explore_receipt_rejects_different_directory(self):
        for sid in ("one", "two"):
            self.session(sid, "explore")
        receipt = dict(mode="explore", goal_sha256=api.text_digest("fix"),
                       sessions=["one", "two"])
        self.assertEqual(api.verify_exploration(self.db, receipt), "fix")
        self.db.execute("UPDATE session_v2 SET directory=? WHERE id=?", ("elsewhere","two"))
        with self.assertRaisesRegex(ValueError, "Wrong session directory"):
            api.verify_exploration(self.db, receipt)

    def test_directed_fixture(self):
        fixture = Path(api.__file__).parents[1]/"fixtures/square.json"
        request = json.loads(fixture.read_text())["explore"]
        self.assertEqual(len(api.prepare(request, False, None)[0]), 2)
        with self.assertRaises(ValueError):
            api.prepare(dict(request, jobs=["one"]), False, None)

    def test_directed_rechecks_live_sessions_and_goal(self):
        for sid in ("a", "b"):
            self.session(sid, "explore")
        receipt = dict(goal="fix", sessions=["a", "b"])
        api.verify_exploration(self.db, receipt)
        for change in (dict(goal="other"), dict(sessions=["a", "fake"]), dict(sessions=["a", "a"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.verify_exploration(self.db, dict(receipt, **change))

    @unittest.skipUnless(os.environ.get("AGS_LAB_SCRATCH"), "Needs disk Scratch")
    def test_resume_without_original_scratch(self):
        root = Path(tempfile.mkdtemp(dir=os.environ["AGS_LAB_SCRATCH"]))
        self.enterContext(patch.object(api, "STORE", root / "delegate"))
        self.enterContext(patch.object(api, "check_ignored"))
        for sid in ("one", "two"):
            self.session(sid, "explore")
        api.save_receipt(KEY, mode="explore", goal_sha256=api.text_digest("fix"),
                         sessions=["one", "two"])
        receipt = api.load_receipt(root / "new", KEY)
        self.assertNotIn("goal", receipt)
        self.assertEqual(api.verify_exploration(self.db, receipt), "fix")
        with self.assertRaises(ValueError):
            api.save_receipt(KEY, mode="work")
        with self.assertRaises(ValueError):
            api.receipt_path(root, "../unsafe")
        text = self.session("lead")
        # The prompt commits to the original KEY, so a new turn key cannot resume it.
        self.db.commit()
        fields = dict(mode="managed", session="lead", hashes={}, prompt_sha256=api.text_digest(text))
        api.save_receipt("2" * 32, **fields)
        with patch.object(api, "database", return_value=self.db):
            with self.assertRaisesRegex(ValueError, "Stale"):
                managed.resume(api, {}, root, "2" * 32)
        with patch.object(api, "load_receipt", return_value=fields), patch.object(api, "database", return_value=self.db):
            self.assertEqual(managed.resume(api, {}, root, KEY)["goal"], "fix")

    def test_existing_legacy_receipt_and_ignored_store(self):
        api.check_ignored()
        with patch.object(api.subprocess, "check_output", return_value=b"tracked.json"):
            with self.assertRaisesRegex(ValueError, "untracked"):
                api.check_ignored()
        with patch.object(api, "STORE", api.ROOT / "never-written"), patch.object(
                Path, "is_file", return_value=True), patch.object(Path, "is_symlink", return_value=False):
            self.assertEqual(api.receipt_path(Path("scratch"), KEY), Path("scratch") / f"delegate-{KEY}.json")

    def test_public_result_keeps_answers_and_handles(self):
        raw = dict(receipt=KEY, reports=[dict(session="ses_example", children=["ses_child"], answer="ok")])
        safe = api.public_result(raw)
        self.assertNotIn("ses_", json.dumps(safe))
        self.assertEqual(safe["reports"][0]["helper_count"], 1)
        self.assertEqual(safe["reports"][0]["answer"], "ok")
        self.assertEqual(safe["receipt"], KEY)
        self.assertEqual(raw["reports"][0]["session"], "ses_example")

    def test_one_level_only(self):
        self.session("lead")
        self.session("helper", parent="lead")
        self.assertEqual(api.verify(self.db, "lead", True), ["helper"])
        with self.assertRaises(ValueError):
            api.verify(self.db, "lead", False)
        self.session("nested", parent="helper")
        with self.assertRaises(ValueError):
            api.verify(self.db, "lead", True)

    def test_wrong_provider_in_child_fails(self):
        self.session("lead")
        self.session("child", parent="lead", model=dict(api.ROUTE, providerID="other"))
        with self.assertRaises(ValueError):
            api.verify(self.db, "lead", True)

    def test_managed_resume_checks_scope_and_rejects_old_turn(self):
        text = self.session("lead")
        receipt = dict(session="lead", goal="fix", hashes={},
                       prompt_sha256=hashlib.sha256(text.encode()).hexdigest())
        with patch.object(api, "load_receipt", return_value=receipt), \
                patch.object(api, "database", return_value=self.db):
            self.assertFalse(managed.resume(api, {}, None, KEY)["passed"])
            with self.assertRaises(ValueError):
                managed.resume(api, {}, None, "2"*32)
            receipt["hashes"]["extra.py"] = "abc"
            with self.assertRaises(ValueError):
                managed.resume(api, {}, None, KEY)

    def test_shared_review_keeps_chat_out_of_grants_and_test_credit(self):
        text = self.session("lead")
        receipt = dict(session="lead", hashes={}, prompt_sha256=api.text_digest(text))
        def add(seq, body):
            self.db.execute("INSERT INTO session_message VALUES(?,?,?,?,?)",
                            (str(seq), "lead", "user", seq, json.dumps(dict(text=body))))
        fixture = Path(api.__file__).parents[1]/"fixtures/shared.json"
        for seq, body in enumerate(json.loads(fixture.read_text())["direct"], start=3):
            add(seq, body)
        self.db.commit()
        with patch.object(api, "load_receipt", return_value=receipt), \
                patch.object(api, "database", return_value=self.db):
            with self.assertRaisesRegex(ValueError, "shared=true"):
                managed.resume(api, {}, None, KEY)
            got = managed.resume(api, {}, None, KEY, shared=True)
            self.assertEqual((got["manual_messages"], got["hashes"], got["passed"]), (2, {}, False))
            receipt["hashes"] = {"test.py":"fake"}
            with self.assertRaisesRegex(ValueError, "edit grants"):
                managed.resume(api, {}, None, KEY, shared=True)
            receipt["hashes"] = {}
            add(5, text.replace("fix", "other"))
            with self.assertRaisesRegex(ValueError, "Stale"):
                managed.resume(api, {}, None, KEY, shared=True)

    def test_shared_review_is_explicit_and_denies_authority(self):
        fixture = Path(api.__file__).parents[1]/"fixtures/shared.json"
        req = dict(json.loads(fixture.read_text())["review"], receipt=KEY)
        self.assertTrue(managed.shared_review(req, "managed"))
        for extra in ({"files":{}}, {"read":[]}, {"commands":[]}, {"shared":"true"}):
            with self.assertRaises(ValueError):
                managed.shared_review({**req, **extra}, "managed")
        with self.assertRaises(ValueError):
            managed.shared_review(req, "commit")
        with self.assertRaises(ValueError):
            managed.shared_review(dict(shared=True), "managed")

    def test_shared_review_uses_latest_managed_turn_and_original_workspace(self):
        old = self.session("lead")
        self.db.execute("INSERT INTO session_message VALUES(?,?,?,?,?)",
                        ("direct", "lead", "user", 3, json.dumps(dict(text="new idea"))))
        key = "2"*32
        latest = managed.RULES+"\n\n"+json.dumps(dict(turn=key, goal="fix", shared=True))
        self.db.execute("INSERT INTO session_message VALUES(?,?,?,?,?)",
                        ("new", "lead", "user", 4, json.dumps(dict(text=latest))))
        self.db.commit()
        old_receipt = dict(session="lead", hashes={}, prompt_sha256=api.text_digest(old))
        new_receipt = dict(session="lead", shared=True, hashes={}, prompt_sha256=api.text_digest(latest))
        with patch.object(api, "database", return_value=self.db), \
                patch.object(api, "load_receipt", side_effect=lambda s,k:
                             {KEY:old_receipt,key:new_receipt}[k]):
            with self.assertRaisesRegex(ValueError, "Stale"):
                managed.resume(api, {}, None, KEY, shared=True)
            self.assertEqual(managed.resume(api, {}, None, key, shared=True)["manual_messages"],1)
            self.db.execute("UPDATE session_v2 SET directory='elsewhere'")
            with self.assertRaisesRegex(ValueError, "Wrong session"):
                managed.resume(api, {}, None, key, shared=True)

    def test_sibling_directory_cannot_get_grants(self):
        with patch.object(api.subprocess, "check_output", return_value="/other-project"):
            for work, rules in ((True, []), (False, [api.HELP])):
                with self.assertRaisesRegex(ValueError, "assigned AGS"):
                    api.environment(None, work, rules, shared_review=True)
            with self.assertRaisesRegex(ValueError, "assigned AGS"):
                api.environment(None, False)

    def test_resume_cli_uses_exact_session_and_returns_only_final_text(self):
        text = self.session("lead")
        def event(kind, **part):
            return json.dumps(dict(type=kind, sessionID="lead", part=part))
        stream = "\n".join([event("text", text="waiting"), event("step_start"),
                            event("text", text="done"), event("step_finish", reason="stop")])
        with patch.object(api, "command", return_value=stream) as call, \
                patch.object(api, "database", return_value=self.db):
            result = api.run_session({}, "managed", text, resume="lead")
            self.assertEqual(result["answer"], "done")
            args = call.call_args.args
            self.assertEqual(args[args.index("--session")+1], "lead")
            with self.assertRaises(ValueError):
                api.run_session({}, "managed", text, resume="other")

    def test_only_latest_tests_after_last_edit_count(self):
        self.session("lead")
        def tool(i, name, code=0):
            state = dict(input=dict(command=TEST), status="completed", metadata=dict(exit=code))
            self.db.execute("INSERT INTO session_part VALUES(?,?,?,?,?)",
                            ("lead", "lead1", "tool", i, json.dumps(dict(name=name, state=state))))
            return managed.evidence(self.db, "lead", [TEST])[2]
        self.assertTrue(tool(1, "shell"))
        self.assertFalse(tool(2, "edit"))
        self.assertFalse(tool(3, "shell", None))
        self.assertTrue(tool(4, "shell"))
        self.assertFalse(tool(5, "shell", 1))
        self.assertTrue(tool(6, "shell"))
        self.assertFalse(tool(7, "write"))
        self.assertTrue(tool(8, "shell"))
        self.assertFalse(tool(9, "apply_patch"))
        self.assertTrue(tool(10, "shell"))
        self.db.execute("INSERT INTO session_message VALUES('u','lead','user',3,'{}')")
        self.assertFalse(managed.evidence(self.db, "lead", [TEST])[2])


class PermissionTests(unittest.TestCase):
    def test_grants_new_empty_untracked_file_is_scoped(self):
        name = "one.py"
        files = {name: hashlib.sha256(b"").hexdigest()}
        with patch.object(managed, "hashes", side_effect=lambda d: d), \
                patch.object(managed, "target", side_effect=lambda n: "/neo/" + n), \
                patch.object(managed, "git", side_effect=["", f"?? {name}\0"]) as git:
            rules = managed.grants(dict(files=files), dict(hashes={}))
        self.assertEqual(rules, [
            dict(action="read", resource=name, effect="allow"),
            dict(action="read", resource="/neo/" + name, effect="allow"),
            dict(action="edit", resource=name, effect="allow"),
            dict(action="edit", resource="/neo/" + name, effect="allow"),
        ])
        git.assert_any_call("ls-files", "-z", "--", name)
        git.assert_any_call("status", "--porcelain", "--untracked-files=all", "-z", "--", name)

    def test_grants_rejects_nonempty_or_ignored_untracked_files(self):
        name = "one.py"
        previous = dict(hashes={})
        cases = [
            (b"data", f"?? {name}\0", "Untracked file must be empty"),
            (b"", "", "Expected a clean tracked file or pre-created empty untracked file"),
            (b"", "?? other\0", "Expected a clean tracked file or pre-created empty untracked file"),
        ]
        for content, status, message in cases:
            files = {name: hashlib.sha256(content).hexdigest()}
            with patch.object(managed, "hashes", side_effect=lambda d: d), \
                    patch.object(managed, "target", side_effect=lambda n: "/neo/" + n), \
                    patch.object(managed, "git", side_effect=["", status]):
                with self.assertRaisesRegex(ValueError, message):
                    managed.grants(dict(files=files), previous)

    def test_grants_rejects_dirty_tracked_file(self):
        name = "one.py"
        with patch.object(managed, "hashes", side_effect=lambda d: d), \
                patch.object(managed, "target", side_effect=lambda n: "/neo/" + n), \
                patch.object(managed, "git", side_effect=[f"{name}\0", " M one.py\0"]) as git:
            with self.assertRaisesRegex(ValueError, "Existing work in one.py"):
                managed.grants(dict(files={name: "dirty-hash"}), dict(hashes={}))
        self.assertEqual(git.call_count, 2)

    def test_grants_accepts_clean_tracked_file_without_empty_hash(self):
        name = "one.py"
        with patch.object(managed, "hashes", side_effect=lambda d: d), \
                patch.object(managed, "target", side_effect=lambda n: "/neo/" + n), \
                patch.object(managed, "git", side_effect=[f"{name}\0", ""]) as git:
            rules = managed.grants(dict(files={name: "tracked-hash"}), dict(hashes={}))
        self.assertEqual(rules, [
            dict(action="read", resource=name, effect="allow"),
            dict(action="read", resource="/neo/" + name, effect="allow"),
            dict(action="edit", resource=name, effect="allow"),
            dict(action="edit", resource="/neo/" + name, effect="allow"),
        ])
        self.assertEqual(git.call_count, 2)

    # Literal grants expire at the end of each turn.
    def test_grants_are_per_turn_and_commands_are_literal(self):
        previous = dict(hashes={})
        self.assertFalse(managed.grants({}, previous))
        for cmd in (TEST, "python3 -B -m pytest -p no:cacheprovider tests/a.py::test_x",
                    "ags-graph trace _lib/env_paths.py --limit 3"):
            self.assertEqual(managed.grants(dict(commands=[cmd]), previous)[0]["resource"], cmd)
        for cmd in ("git push", "sh", "ags-graph overview | head", TEST+" && echo bad",
                    TEST+" --other", TEST+" /absolute", "ags-graph brief ../AGENTS.md"):
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                managed.grants(dict(commands=[cmd]), previous)

    def test_refuse_discovery_edits_dirty_files_and_hash_drift(self):
        with self.assertRaises(ValueError):
            managed.grants(dict(files={"a.py": "abc"}), {})
        with patch.object(managed, "hashes", side_effect=lambda names: {p:"now" for p in names}), \
                patch.object(managed, "git", return_value=" M a.py"):
            for value in ("old", "now"):
                with self.assertRaises(ValueError):
                    managed.grants(dict(files={"a.py": value}), dict(hashes={}))

    def test_forbidden_paths(self):
        for p in ("../outside", "/etc/passwd", ".git/config", "a/../b", ".aws/key"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                managed.target(p)

    def test_commit_requires_approval_passed_tests_clean_index_and_exact_staged_bytes(self):
        content = b"reviewed"
        files = {"one.py": hashlib.sha256(content).hexdigest()}
        receipt = dict(session="lead", hashes=files, passed=True)
        request = dict(message="test commit", approved=files)
        path = managed.NEO / "one.py"
        with patch.object(managed, "hashes", return_value=files), \
                patch.object(managed, "git") as git, \
                patch.object(managed, "target", return_value=path):
            for prev, req in [(receipt, dict(request, approved={})), (dict(receipt, passed=False), request)]:
                with self.assertRaises(ValueError):
                    managed.commit(api, prev, req)
            git.assert_not_called()
            git.return_value = "other.py"
            with self.assertRaises(ValueError):
                managed.commit(api, receipt, request)
            self.assertEqual(git.call_count, 1)
            git.assert_called_once_with("diff", "--cached", "--name-only")

            git.reset_mock()
            git.side_effect = ["", "one.py\0", "one.py\0", "", "", "one.py\0", b"unexpected"]
            with self.assertRaisesRegex(ValueError, "Staged contents changed"):
                managed.commit(api, receipt, request)
            self.assertEqual(git.call_count, 7)
            self.assertNotIn("commit", [c.args[0] for c in git.call_args_list])

            git.reset_mock()
            git.side_effect = ["", "one.py\0", "one.py\0two.py\0"]
            with self.assertRaisesRegex(ValueError, "changed paths"):
                managed.commit(api, receipt, request)
            self.assertEqual(git.call_count, 3)
            self.assertNotIn("commit", [c.args[0] for c in git.call_args_list])

            git.reset_mock()
            git.side_effect = [
                "", "one.py\0", "one.py\0", "", "", "one.py\0", content,
                "", "revision\n", "one.py\0", content,
            ]
            self.assertEqual(managed.commit(api, receipt, request)["commit"], "revision")
            self.assertEqual(git.call_count, 11)
            git.assert_any_call("ls-files", "-z", "--", "one.py")
            git.assert_any_call("diff", "--relative", "--name-only", "-z", "HEAD", "--", "one.py")
            git.assert_any_call("add", "--", "one.py")
            git.assert_any_call("show", ":one.py", binary=True)
            git.assert_any_call("commit", "--only", "-m", "test commit", "--", "one.py")
            git.assert_any_call("diff-tree", "--root", "--no-commit-id", "--no-renames",
                                "--name-only", "-r", "-z", "revision")
            git.assert_any_call("show", "revision:one.py", binary=True)

    def test_untouched_grant_does_not_require_staging(self):
        content = b"new file"
        known = {
            "one.py": hashlib.sha256(content).hexdigest(),
            "two.py": hashlib.sha256(b"unchanged").hexdigest(),
        }
        receipt = dict(session="lead", hashes=known, passed=True)
        request = dict(message="test", approved={"one.py": known["one.py"]})
        path = managed.NEO / "one.py"
        with patch.object(managed, "hashes", return_value=known), \
                patch.object(managed, "git") as git, \
                patch.object(managed, "target", return_value=path):
            git.side_effect = ["", "one.py\0two.py\0", "one.py\0", "", "", "other\0"]
            with self.assertRaisesRegex(ValueError, "Staged set changed"):
                managed.commit(api, receipt, request)
            self.assertEqual(git.call_count, 6)
            git.assert_any_call("ls-files", "-z", "--", "one.py", "two.py")
            git.assert_any_call("add", "--", "one.py")
            self.assertNotIn(("add", "--", "two.py"), [c.args for c in git.call_args_list])
            self.assertNotIn("commit", [c.args[0] for c in git.call_args_list])

            git.reset_mock()
            git.side_effect = [
                "", "two.py\0", "", "", "", "one.py\0", content,
                "", "revision\n", "one.py\0", content,
            ]
            result = managed.commit(api, receipt, request)
            self.assertEqual(result, dict(commit="revision", session="lead", files=["one.py"]))
            self.assertEqual(git.call_count, 11)
            git.assert_any_call("ls-files", "-z", "--", "one.py", "two.py")
            git.assert_any_call("diff", "--relative", "--name-only", "-z", "HEAD", "--",
                                "one.py", "two.py")
            git.assert_any_call("add", "--", "one.py")
            git.assert_any_call("commit", "--only", "-m", "test", "--", "one.py")
            self.assertNotIn(("add", "--", "two.py"), [c.args for c in git.call_args_list])


class ScratchResolutionTests(unittest.TestCase):
    def _disk_tmpdir(self):
        supplied = os.environ.get("AGS_LAB_SCRATCH")
        base = api.resolve_scratch(Path(supplied) if supplied else None)
        return Path(tempfile.mkdtemp(prefix="delegate_test_", dir=base))

    def test_codex_turn_enforces_strict_codex_scratch(self):
        with patch.dict(os.environ, {"CODEX_THREAD_ID": "codex-thread-123"}, clear=False), \
                patch.object(api.lab, "resolve_scratch", side_effect=RuntimeError("strict codex check")) as call:
            with self.assertRaisesRegex(RuntimeError, "strict codex check"):
                api.resolve_scratch(None)
            call.assert_called_once_with(None)

    def test_non_codex_uses_explicit_disk_backed_scratch(self):
        disk_dir = self._disk_tmpdir()
        env = {k: v for k, v in os.environ.items() if k != "CODEX_THREAD_ID"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(api.lab, "resolve_scratch", side_effect=RuntimeError("no codex turn")):
            self.assertEqual(api.resolve_scratch(disk_dir), disk_dir.resolve())

    def test_non_codex_defaults_to_gitignored_disk_scratch(self):
        self.enterContext(patch.object(api, "ROOT", self._disk_tmpdir()))
        env = {k: v for k, v in os.environ.items() if k != "CODEX_THREAD_ID"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(api.lab, "resolve_scratch", side_effect=RuntimeError("no codex turn")):
            resolved = api.resolve_scratch(None)
            self.assertEqual(resolved, (api.ROOT / api.DEFAULT_SCRATCH_SUBPATH).resolve())
            self.assertTrue(resolved.is_dir())
            self.assertFalse(api._is_ram_backed(resolved))

    def test_non_codex_rejects_ram_backed_scratch(self):
        env = {k: v for k, v in os.environ.items() if k != "CODEX_THREAD_ID"}
        disk_dir = self._disk_tmpdir()
        with patch.dict(os.environ, env, clear=True), \
                patch.object(api.lab, "resolve_scratch", side_effect=RuntimeError("no codex turn")):
            if Path("/dev/shm").is_dir():
                with self.assertRaisesRegex(ValueError, "RAM-backed"):
                    api.resolve_scratch(Path("/dev/shm"))
            with patch.object(api, "_mount_fstype", return_value="tmpfs"):
                with self.assertRaisesRegex(ValueError, "RAM-backed"):
                    api.resolve_scratch(disk_dir)

    def test_non_codex_rejects_symlink_and_tracked_repo_dirs(self):
        env = {k: v for k, v in os.environ.items() if k != "CODEX_THREAD_ID"}
        disk_dir = self._disk_tmpdir()
        link = disk_dir / "link"
        link.symlink_to(disk_dir)
        with patch.dict(os.environ, env, clear=True), \
                patch.object(api.lab, "resolve_scratch", side_effect=RuntimeError("no codex turn")):
            with self.assertRaisesRegex(ValueError, "symlink"):
                api.resolve_scratch(link)
            with self.assertRaisesRegex(ValueError, "approved scratch root"):
                api.resolve_scratch(api.ROOT / "CAPABILITY")


if __name__ == "__main__":
    unittest.main()

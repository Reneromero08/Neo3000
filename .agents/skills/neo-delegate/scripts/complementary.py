"""Optional parallel jobs with separate evidence and resumable verified answers."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import hashlib
import json
import secrets
import sqlite3
import subprocess
import sys
from time import monotonic

MODE = "complementary"
BRIEF = """Work independently using only your assigned evidence and the shared brief.
Complete this one assignment. Return the requested deliverable and distinguish
observations from inferences. Give source locations or a reproducible check
when relevant. Note missing evidence or a counterexample if you see one.
Do not infer other workers' answers. No helpers, tools or execution claims."""


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prepare(api, request):
    api.require(isinstance(request, dict) and
                request.keys() <= {"goal", "context", "jobs", "receipt"},
                "Expected a goal, optional shared context, jobs and optional receipt")
    api.require(api.nonempty(request.get("goal")) and isinstance(request.get("context", ""), str),
                "Supply a goal and only text as shared context")
    jobs = request.get("jobs")
    api.require(isinstance(jobs, list) and len(jobs) >= 2, "Supply at least two complementary jobs")
    briefs = {}
    assignments = set()
    for j in jobs:
        api.require(isinstance(j, dict) and j.keys() <= {"id", "assignment", "context"}
                    and api.nonempty(j.get("id")) and api.nonempty(j.get("assignment"))
                    and isinstance(j.get("context", ""), str),
                    "Each job needs an id, assignment and optional text context")
        name, task = j["id"].strip(), j["assignment"].strip()
        context = j.get("context", "")
        signature = (task, context.strip())
        api.require(name not in briefs and signature not in assignments,
                    "Use distinct IDs and vary the assignment or the evidence")
        assignments.add(signature)
        # Build the sole payload the worker sees. Never serialize the job list here.
        briefs[name] = dict(goal=request["goal"], shared=request.get("context", ""),
                            assignment=task, context=context)
    return briefs


def recover(api, env, path, prompt):
    api.require(path.is_file() and not path.is_symlink(), "Invalid job receipt")
    stored = json.loads(path.read_text())
    sid = stored["session"]
    with api.database(env) as db:
        api.verify(db, sid, False)
        api.require(api.session_input(db, sid, MODE) == prompt.strip(), "Changed worker input")
        # Fetch only final assistant text. The run store holds pointers and digests.
        rows = db.execute("""
            SELECT data FROM session_part WHERE session_id=? AND type='text'
              AND message_id=(SELECT id FROM session_message WHERE session_id=?
                              AND type='assistant' ORDER BY seq DESC LIMIT 1)
            ORDER BY ordinal
        """, (sid, sid))
        answer = "\n".join(json.loads(r[0])["text"] for r in rows)
    api.require(api.nonempty(answer) and digest(answer) == stored["answer_sha256"],
                "Changed or missing worker answer")
    return dict(session=sid, children=[], model=api.MODEL, answer=answer)


def execute(api, scratch, request):
    briefs = prepare(api, request)
    env, contract = api.environment(scratch, False)
    key = request["receipt"] if "receipt" in request else secrets.token_hex(16)
    if "receipt" in request:
        receipt = api.load_receipt(scratch, key)
        api.require(receipt.get("mode") == MODE, "Wrong receipt mode")
    prompts = {}
    for job, brief in briefs.items():
        # Bind each session to this batch and job without forwarding the receipt.
        payload = dict(brief, reference=digest(key + "/" + job))
        prompts[job] = "\n\n".join((api.RULES, contract, BRIEF, json.dumps(payload, ensure_ascii=False)))
    manifest = {job: digest(text) for job, text in prompts.items()}
    if "receipt" in request:
        api.require(receipt["inputs"] == manifest, "Changed brief or jobs. Start a fresh batch.")
    else:
        api.save_receipt(key, mode=MODE, inputs=manifest)

    def progress(**status):
        print(json.dumps(dict(receipt=key, **status)), file=sys.stderr, flush=True)

    progress(status="started")
    started = monotonic()
    results = {}
    store, writer = api.session_store()
    receipt_path = api.receipt_path(scratch, key)
    with receipt_path.open("r") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pending = {}
        for job, text in prompts.items():
            path = store / f"result-{manifest[job]}.json"
            if receipt_path.parent == scratch and not (path.exists() or path.is_symlink()):
                legacy = scratch / path.name
                if legacy.exists() or legacy.is_symlink():
                    path = legacy
            if path.exists() or path.is_symlink():
                results[job] = dict(recover(api, env, path, text), reused=True)
                progress(job=job, status="reused")
            else:
                pending[job] = path
        if pending:
            api.preflight(env, False)
            errors = {}
            with ThreadPoolExecutor(max_workers=len(pending)) as pool:
                futures = {pool.submit(api.run_session, env, MODE, prompts[j]): j for j in pending}
                for future in as_completed(futures):
                    job = futures[future]
                    try:
                        report = future.result()
                        api.require(not report["children"] and report["model"] == api.MODEL,
                                    "Unexpected worker or model")
                        record = dict(session=report["session"], answer_sha256=digest(report["answer"]))
                        path = pending[job]
                        tmp = path.with_suffix("." + secrets.token_hex(8) + ".pending")
                        with writer.open_auto(tmp, "x") as out:
                            json.dump(record, out)
                        writer.safe_rename(tmp, path)
                        results[job] = dict(report, reused=False)
                    except (OSError, ValueError, RuntimeError, KeyError, TypeError,
                            sqlite3.Error, subprocess.CalledProcessError) as exc:
                        errors[job] = str(exc)
                    progress(job=job, status="failed" if job in errors else "verified",
                             elapsed_s=round(monotonic()-started, 2))
            api.require(not errors, f"Batch incomplete. Resume with receipt {key}. {errors}")

    api.require(len({r["session"] for r in results.values()}) == len(briefs),
                "Expected independent worker sessions")
    reports = [dict(results[j], job=j, input_sha256=manifest[j],
                    answer_sha256=digest(results[j]["answer"])) for j in briefs]
    return dict(phase=MODE, receipt=key, reports=reports)

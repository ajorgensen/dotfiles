import json
import os
from pathlib import Path
import pty
import signal
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/scripts/council"

# Exercise the real CLI protocols without starting a paid session.
PROVIDER = r'''
import json, os, pathlib, sys, time
provider = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
if provider == "agy":
    prompt = next(arg.split("=", 1)[1] for arg in args if arg.startswith("--print="))
else:
    prompt = sys.stdin.read()
events = [json.loads(line) for line in prompt.splitlines() if line.startswith("{")]
messages = [row["message"] for row in events]
with open(provider + ".calls", "a") as log:
    print(json.dumps(dict(args=args, prompt=prompt)), file=log)

reply = "/pass"
if provider == "codex":
    if "No one else has anything to add" in prompt:
        reply = "/close No more comments."
    elif "include the human" in messages:
        reply = "/close Included the human."
    elif "second idea" in messages:
        reply = "/close Both ideas heard."
    elif "first idea" in messages:
        if os.environ.get("HOLD"):
            pathlib.Path("composing").touch()
            while not pathlib.Path("release").exists():
                time.sleep(0.02)
            reply = "/close Old summary"
    elif "You are the user-designated moderator" in prompt:
        reply = "Any ideas?"
    print(json.dumps(dict(type="thread.started", thread_id="sol-id")))
    print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=reply))))
elif provider == "agy":
    if "Any ideas?" in messages:
        reply = os.environ.get("FIRST_IDEA", "first idea")
    print(json.dumps(dict(conversation_id="neon-id", response=reply)))
else:
    if "first idea" in messages:
        reply = "second idea"
    print(json.dumps(dict(session_id="ivy-id", result=reply)))
'''


class CouncilTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.env = dict(os.environ, PATH=str(self.base), COUNCIL_DIR=str(self.base / "rooms"))
        for name in ("codex", "agy", "claude"):
            stub = self.base / name
            stub.write_text(f"#!{sys.executable}\n" + PROVIDER)
            stub.chmod(0o700)
            self.env[f"COUNCIL_{name.upper()}_BIN"] = str(ROOT / "scripts/scripts" / name)
        self.start = [
            "start", "fruit", "--topic", "Share ideas", "--name", "AJ",
            "--moderator", "sol", "--seat", "codex:name=sol", "--seat", "agy:name=neon",
        ]

    def cli(self, *args, code=0, text=None):
        result = subprocess.run(
            [sys.executable, "-B", CLI, *args], cwd=self.base, env=self.env,
            timeout=12, capture_output=True, text=True, input=text,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout

    def history(self):
        return [json.loads(line) for line in self.cli("get", "fruit", "--json").splitlines()]

    def start_while_moderator_is_writing(self, stdin=subprocess.DEVNULL):
        proc = subprocess.Popen(
            [sys.executable, "-B", CLI, *self.start], cwd=self.base,
            env=dict(self.env, HOLD="yes"), text=True, stdin=stdin,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.addCleanup(proc.__exit__, None, None, None)
        self.addCleanup(lambda: proc.send_signal(signal.SIGINT) if proc.poll() is None else None)
        deadline = time.monotonic() + 8
        while not (self.base / "composing").exists():
            if proc.poll() is not None:
                self.fail(proc.communicate())
            self.assertLess(time.monotonic(), deadline, "moderator never received the first idea")
            time.sleep(0.05)
        return proc

    def test_peers_contribute_freely_and_only_public_messages_are_saved(self):
        self.cli(*self.start, "--seat", "claude:name=ivy")
        rows = self.history()
        self.assertEqual([r["name"] for r in rows], ["AJ", "sol", "neon", "ivy", "sol"])
        self.assertEqual([r["message"] for r in rows], [
            "Share ideas", "Any ideas?", "first idea", "second idea", "Both ideas heard.",
        ])
        self.assertEqual(rows[-1]["kind"], "close")
        self.assertEqual(rows[0]["moderator"], "sol")
        calls = [json.loads(line) for line in (self.base / "codex.calls").read_text().splitlines()]
        self.assertEqual(calls[0]["args"][:3], ["exec", "--sandbox", "read-only"])
        self.assertEqual(calls[-1]["args"][:4], ["exec", "--sandbox", "read-only", "resume"])
        self.assertIn("sol-id", calls[-1]["args"])
        self.cli("post", "AJ", "fruit", "late", code=1)
        self.cli("resume", "fruit", code=1)
        self.cli(*self.start, code=1)
        self.assertEqual(self.history(), rows)

    def test_chat_during_summary_requires_moderator_to_read_new_message(self):
        proc = self.start_while_moderator_is_writing()
        self.cli("resume", "fruit", code=1)
        output = self.cli("chat", "AJ", "fruit", text="include the human\n/quit\n")
        self.assertIn("first idea", output)
        (self.base / "release").touch()
        output, err = proc.communicate(timeout=6)
        self.assertEqual(proc.returncode, 0, err)
        self.assertNotIn("Old summary", output)
        self.assertEqual(self.history()[-1]["message"], "Included the human.")

    def test_human_stop_cancels_a_busy_provider(self):
        proc = self.start_while_moderator_is_writing()
        self.cli("stop", "AJ", "fruit")
        output, err = proc.communicate(timeout=4)
        self.assertEqual(proc.returncode, 0, err)
        self.assertIn("[stop]", output)
        self.assertEqual(self.history()[-1]["kind"], "stop")

    def test_starter_can_type_in_the_running_terminal(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        proc = self.start_while_moderator_is_writing(stdin=slave)
        os.write(master, b"hold that thought\n/stop\n")
        output, err = proc.communicate(timeout=4)
        self.assertEqual(proc.returncode, 0, err)
        self.assertIn("AJ: hold that thought", output)
        self.assertEqual(self.history()[-1]["kind"], "stop")

    def test_non_moderator_cannot_close_and_moderator_can_conclude_after_silence(self):
        self.env["FIRST_IDEA"] = "/close Premature"
        self.cli(*self.start)
        self.assertEqual([row["message"] for row in self.history()], [
            "Share ideas", "Any ideas?", "No more comments.",
        ])

    def test_restart_reads_offline_posts_without_repeating_previous_replies(self):
        proc = self.start_while_moderator_is_writing()
        proc.send_signal(signal.SIGINT)
        proc.communicate(timeout=4)
        self.cli("post", "AJ", "fruit", "include the human")
        self.cli("resume", "fruit")
        self.assertEqual([r["message"] for r in self.history()], [
            "Share ideas", "Any ideas?", "first idea", "include the human", "Included the human.",
        ])

    def test_manual_participant_can_hear_other_agents_but_not_itself(self):
        self.cli("join", "sage", "fruit")
        self.cli("post", "--agent", "sage", "fruit", "my idea")
        self.cli("post", "--agent", "ivy", "fruit", "@sage? Tell me more")
        row = self.cli("wait", "sage", "fruit", "--since", "1", "--timeout", "0")
        self.assertEqual(json.loads(row)["message"], "@sage? Tell me more")
        self.cli("post", "--agent", "ivy", "fruit", "/stop")
        self.cli("chat", "AJ", "fruit", text="/stop\n")
        self.assertEqual(self.history()[-1]["kind"], "stop")

    def test_invalid_moderator_does_not_create_a_room(self):
        self.cli(*self.start, "--moderator", "other", code=1)
        self.assertEqual(self.cli("rooms"), "")

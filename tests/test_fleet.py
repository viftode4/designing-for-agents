"""End to end: build the example fleet and check that each script reads its faults off the transcripts.

Run with: python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
AGENT = "agents/([^/]+)"


def run(script, *args):
    done = subprocess.run([sys.executable, os.path.join(ROOT, script), *args], capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


class FleetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        code, out, err = run("examples/make_fleet.py", cls.folder)
        assert code == 0, err
        cls.transcripts = os.path.join(cls.folder, "transcripts")

    def json_of(self, script, *args):
        code, out, err = run(script, *args, "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_the_fleet_is_the_same_every_time(self):
        other = tempfile.mkdtemp()
        run("examples/make_fleet.py", other)
        first = self.json_of("scripts/adoption.py", self.transcripts, "--agent", AGENT)
        second = self.json_of("scripts/adoption.py", os.path.join(other, "transcripts"), "--agent", AGENT)
        self.assertEqual(first["commands"], second["commands"])

    def test_adoption_names_the_tools_nobody_calls(self):
        result = self.json_of("scripts/adoption.py", self.transcripts, "--agent", AGENT,
                              "--tools-dir", os.path.join(self.folder, "bin"))
        self.assertEqual(result["agents"], 8)
        tools = {tool["name"]: tool for tool in result["tools_dirs"][0]["tools"]}
        self.assertEqual(len(tools), 13)
        self.assertEqual({name for name, tool in tools.items() if not tool["calls"]},
                         {"costview", "digest", "handoff", "retro", "triage"})
        self.assertEqual({name for name, tool in tools.items() if tool["calls"] and tool["agents"] == 1},
                         {"findings", "lint-notes", "loop"})
        self.assertEqual(tools["fleet"]["agents"], 8)

    def test_adoption_can_split_one_program_into_its_verbs(self):
        result = self.json_of("scripts/adoption.py", self.transcripts, "--agent", AGENT, "--sub", "fleet", "--match", "^fleet")
        self.assertEqual({row["name"] for row in result["commands"]},
                         {"fleet who", "fleet inbox", "fleet sleep", "fleet tell"})

    def test_session_shape_places_runs_and_finds_the_opening_ritual(self):
        result = self.json_of("scripts/session_shape.py", self.transcripts, "--agent", AGENT, "--sub", "fleet",
                              "--deliver", "^fleet tell", "--read", "^fleet (who|inbox|sleep)", "--notes", r"NOTES\.md$")
        self.assertEqual(result["runs"], 115)
        self.assertEqual(result["delivered"] + result["only_edited"] + result["only_looked"], result["runs_with_calls"])
        self.assertGreater(result["only_looked"], result["delivered"])          # most wakes had nothing to act on
        self.assertEqual(result["openings"][0], ["fleet who → fleet inbox → tail", 115])
        self.assertEqual(result["slowest"][0][0], "python3 score.py")            # scoring by hand is where time goes
        self.assertGreater(result["error_share_of_results"], 0)

    def test_session_shape_finds_answers_that_never_change_and_writes_that_do_not_land(self):
        result = self.json_of("scripts/session_shape.py", self.transcripts, "--agent", AGENT, "--sub", "fleet")
        same = {name: (count, of) for name, count, of in result["same_answer"]}
        self.assertIn("fleet who", same)                       # asked every wake, same line back
        self.assertGreater(same["fleet who"][0], same["fleet who"][1] // 2)
        self.assertGreater(result["same_answer_share_of_calls"], 0.5)
        unseen = {name: (count, of) for name, count, of in result["writes_the_next_read_did_not_show"]}
        self.assertIn("NOTES.md", unseen)                      # appended to all day, and it reads the same
        code, out, err = run("scripts/session_shape.py", self.transcripts, "--agent", AGENT)
        self.assertIn("check this first", out)

    def test_notes_are_housekeeping_only_when_named(self):
        plain = self.json_of("scripts/session_shape.py", self.transcripts, "--agent", AGENT)
        named = self.json_of("scripts/session_shape.py", self.transcripts, "--agent", AGENT, "--notes", r"NOTES\.md$")
        self.assertGreater(named["only_looked"], plain["only_looked"])

    def test_context_cost_finds_the_unbounded_listing(self):
        result = self.json_of("scripts/context_cost.py", self.transcripts, "--agent", AGENT)
        self.assertEqual(result["sessions"], 16)
        self.assertEqual(result["carried"][0]["command"], "cat")
        self.assertGreater(result["carried"][0]["largest_result_tokens"], 10000)
        self.assertGreater(result["cost_shares"]["re-read from cache"], 0.5)

    def test_prompt_audit_measures_resent_text(self):
        result = self.json_of("scripts/prompt_audit.py", "--transcripts", self.transcripts)
        self.assertEqual(result["prompts"], 115)
        self.assertGreater(result["median_share_already_sent"], 0.9)
        self.assertEqual(result["sessions_with_recorded_preamble"], 6)           # the Codex sessions

    def test_prompt_audit_reads_a_file(self):
        result = self.json_of("scripts/prompt_audit.py", os.path.join(self.folder, "AGENTS.md"))[0]
        self.assertEqual(len(result["patch_lines"]), 4)
        self.assertIsNone(result["first_command_at"])
        self.assertGreater(result["asks"], 10)

    def test_trial_score_reads_the_failed_first_guess(self):
        folder = os.path.join(self.transcripts, "claude", "projects", "-srv-agents-ada-home")
        code, out, err = run("scripts/trial_score.py", folder, "--success", "deploy run", "--attempt", "^deploy", "--json")
        result = json.loads(out)
        self.assertTrue(result["succeeded"])
        self.assertEqual(result["failed_attempts_before_success"], 1)
        self.assertEqual(result["attempts"][0][2], "failed")

    def test_trial_score_says_when_nothing_succeeded(self):
        folder = os.path.join(self.transcripts, "claude", "projects", "-srv-agents-eli-home")
        code, out, err = run("scripts/trial_score.py", folder, "--success", "deploy run")
        self.assertEqual(code, 1)
        self.assertIn("NEVER SUCCEEDED", out)

    def test_scripts_explain_themselves_and_fail_cleanly(self):
        for script in ("adoption", "session_shape", "context_cost", "prompt_audit", "trial_score"):
            code, out, err = run("scripts/%s.py" % script, "--help")
            self.assertEqual(code, 0, script)
            self.assertIn(script, out)
        empty = tempfile.mkdtemp()
        for script in ("adoption", "session_shape", "context_cost"):
            code, out, err = run("scripts/%s.py" % script, empty)
            self.assertEqual(code, 2, script)
            self.assertIn("no transcripts found", err)


if __name__ == "__main__":
    unittest.main()

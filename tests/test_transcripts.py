"""Run with: python3 -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import transcripts as tr  # noqa: E402


def names(command):
    return [shape for shape, _ in tr.shapes(command)]


class ShapeTests(unittest.TestCase):
    def test_program_and_subcommand_without_arguments(self):
        self.assertEqual(names("git -C /repo commit -m 'secret words'"), ["git commit"])
        self.assertEqual(names("gh pr create --title x --body y"), ["gh pr create"])
        self.assertEqual(names("ls -la /private/place"), ["ls"])

    def test_wrappers_can_be_listed_as_commands_too(self):
        listed = [shape for shape, _ in tr.shapes("nohup timeout 30 mytool run &", wrappers=True)]
        self.assertEqual(listed, ["nohup", "timeout", "mytool"])
        self.assertEqual(tr.command_effect("timeout 5 cat x"), "read")

    def test_wrappers_and_assignments_are_skipped(self):
        self.assertEqual(names("FOO=1 timeout 30 nice -n 5 mytool run --fast"), ["mytool"])
        self.assertEqual(names("sudo -u deploy systemctl restart app"), ["systemctl restart"])
        self.assertEqual(names("uv run --quiet python -m pytest tests"), ["python -m pytest"])
        self.assertEqual(names("uv pip install x"), ["uv pip"])

    def test_a_shell_string_is_read_as_its_commands(self):
        self.assertEqual(names('bash -lc "slime tell main hello && wip status"'), ["slime", "wip"])

    def test_pipes_and_lists_give_one_shape_each(self):
        self.assertEqual(names("cat a | grep b && echo done; wc -l c"), ["cat", "grep", "echo", "wc"])

    def test_redirections_are_not_commands(self):
        self.assertEqual(names("make build 2>&1 | tail -5"), ["make build", "tail"])
        self.assertEqual(names("mytool > out.txt 2> err.txt"), ["mytool"])
        self.assertEqual(names("mytool &> all.log"), ["mytool"])

    def test_an_array_assignment_is_data(self):
        self.assertEqual(names("OPTS=(-F /dev/null -o BatchMode=yes); ssh \"${OPTS[@]}\" host date"), ["ssh"])

    def test_heredoc_bodies_are_dropped(self):
        self.assertEqual(names("python3 - <<'E'\nimport os\nos.remove('x')\nE\necho after"), ["python3 -", "echo"])

    def test_interpreters_name_the_script_not_its_arguments(self):
        self.assertEqual(names("python3 bin/report.py --since 2020 --who someone"), ["python3 report.py"])

    def test_command_substitution_is_seen(self):
        self.assertEqual(names("echo $(git rev-parse HEAD)"), ["echo", "git rev-parse"])

    def test_loops_and_conditions_name_only_what_they_run(self):
        self.assertEqual(names("for f in a b; do cat $f; done"), ["cat"])
        self.assertEqual(names("if [ -f x ]; then ./run.sh; else echo no; fi"), ["run.sh", "echo"])
        self.assertEqual(names("[[ -d build ]] && ls build"), ["ls"])

    def test_brace_expansion_and_variables_are_words(self):
        self.assertEqual(names("head -3 docs/{intro,usage}/README.md"), ["head"])
        self.assertEqual(names("echo ${HOME}/x; ls {a,b}/*.txt"), ["echo", "ls"])
        self.assertEqual(names("{ echo a; echo b; } > out.log"), ["echo", "echo"])

    def test_a_function_defined_in_the_command_is_read_through(self):
        self.assertEqual(names("B(){ ssh -o X=1 host \"$1\"; }; B 'ls'; B 'date'"), ["ssh"])
        self.assertEqual(names("function go() { make build; }\ngo && ./run.sh"), ["make build", "run.sh"])

    def test_fragments_of_data_are_not_commands(self):
        self.assertEqual(names("25, | row,refs=1 | *glob* | [x]"), [])

    def test_housekeeping_is_left_out_of_a_call_s_names(self):
        event = tr.Event("call", None, "s", "/a", tool="Bash", command="cd repo && export A=1 && mytool sync")
        self.assertEqual(tr.call_names(event), ["mytool"])


class EffectTests(unittest.TestCase):
    def test_known_readers_read(self):
        self.assertEqual(tr.command_effect("ls -la && cat x | grep y"), "read")
        self.assertEqual(tr.command_effect("git status"), "read")
        self.assertEqual(tr.command_effect("ls 2>/dev/null"), "read")
        self.assertEqual(tr.command_effect("curl -s https://example.com/x"), "read")

    def test_handing_something_over_delivers(self):
        for command in ("git commit -m x", "git add -A && git commit -m x && git push", "gh pr create --title x",
                        "gh api repos/a/b/issues -f title=x", "curl -X POST https://example.com -d a=1",
                        "npm publish", "docker push a/b", "kubectl apply -f x.yml", "vercel deploy --prod"):
            self.assertEqual(tr.command_effect(command), "deliver", command)

    def test_lasting_writes_change(self):
        for command in ("echo hello > notes.txt", "sed -i s/a/b/ file", "rm -rf build", "cp /tmp/a kept.txt",
                        "git add -A", "npm install", "chmod +x bin/tool", "cat a > \"$d/out\""):
            self.assertEqual(tr.command_effect(command), "change", command)

    def test_scratch_writes_are_not_changes(self):
        for command in ("touch /tmp/x", "ls /tmp > /tmp/o", "mkdir -p /tmp/a/b && cp f /tmp/a/b/",
                        "echo x 2>&1 | tee /tmp/log", "chmod +x /tmp/s.sh", "cat > /tmp/c.js <<'EOF'\nx\nEOF"):
            self.assertEqual(tr.command_effect(command), "unknown", command)

    def test_everything_else_is_unknown_never_read(self):
        for command in ("python3 train.py", "./deploy.sh", "cat x && mytool", "pytest -q", "git branch", "make"):
            self.assertEqual(tr.command_effect(command), "unknown", command)

    def test_quoted_text_and_heredoc_bodies_are_not_redirects(self):
        self.assertEqual(tr.command_effect("grep 'a > b' file"), "read")
        self.assertEqual(tr.command_effect("python3 - <<'PY'\nprint(1 > 0)\nPY"), "unknown")

    def test_the_caller_can_teach_its_own_commands(self):
        judge = tr.Judge(deliver=r"^mytool (send|publish)", read=r"^mytool (list|show)", notes=r"NEXT\.md$")
        self.assertEqual(tr.command_effect("mytool send a b", judge), "deliver")
        self.assertEqual(tr.command_effect("mytool list | head", judge), "read")
        self.assertEqual(tr.command_effect("mytool sync", judge), "unknown")
        self.assertEqual(tr.command_effect("echo next step >> NEXT.md", judge), "unknown")
        self.assertEqual(tr.command_effect("sed -i s/a/b/ NEXT.md", judge), "unknown")
        self.assertEqual(tr.command_effect("echo next step >> NEXT.md"), "change")

    def test_tools_that_are_not_a_shell(self):
        def effect(tool, path="", judge=tr.PLAIN):
            return tr.call_effect(tr.Event("call", None, "s", "/a", tool=tool, path=path), judge)
        self.assertEqual(effect("Edit", "/repo/a.py"), "change")
        self.assertEqual(effect("Write", "/tmp/scratch.txt"), "unknown")
        self.assertEqual(effect("Write", "/repo/NEXT.md", tr.Judge(notes=r"NEXT\.md$")), "unknown")
        self.assertEqual(effect("Read"), "read")
        self.assertEqual(effect("Agent"), "deliver")
        self.assertEqual(effect("mcp__mail__send_message"), "deliver")
        self.assertEqual(effect("mcp__drive__update_file"), "change")
        self.assertEqual(effect("mcp__drive__search_files"), "read")
        self.assertEqual(effect("mcp__thing__frobnicate"), "unknown")
        self.assertEqual(effect("mcp__thing__frobnicate", judge=tr.Judge(deliver=r"tool:mcp__thing__frob")), "deliver")


class CodexScriptTests(unittest.TestCase):
    def test_shell_text_is_read_out_of_the_javascript(self):
        direct = "text(await tools.exec_command({cmd:`cd repo; git commit -m 'x' && git push`,yield_time_ms:1}))"
        self.assertEqual(names(tr.shell_text("exec", direct)), ["cd", "git commit", "git push"])
        helper = ("store('q',`async(cmd,n=1050)=>{let r=await tools.exec_command({cmd});text(r.output)}`);"
                  "await eval(load('q'))(`ls -la; wip status`)")
        self.assertEqual(tr.shell_text("exec", helper), "ls -la; wip status")
        keyed = 'text(await tools.exec_command({cmd:"sed -i s/a/b/ f.txt; ls"}))'
        self.assertEqual(names(tr.shell_text("exec", keyed)), ["sed", "ls"])

    def test_a_helper_called_with_a_plain_string(self):
        self.assertEqual(tr.shell_text("exec", "await eval(load('rp'))('cuts.jpg')"), "")       # a name, not a command
        quoted = "await eval(load(''))(load('d')+'cd signs; tail -3 scan.log; grep X scan.log')"
        self.assertEqual(names(tr.shell_text("exec", quoted)), ["cd", "tail", "grep"])
        self.assertEqual(names(tr.shell_text("exec", 'await eval(load("c"))("cd lines; wc -l hits",{yield_time_ms:1})')),
                         ["cd", "wc"])

    def test_code_inside_a_heredoc_does_not_hide_the_command(self):
        script = "await eval(load('rail'))(`cat >cross.mjs <<'EOF'\nconst f = async (x) => await g(x)\nEOF\nnode cross.mjs`)"
        self.assertEqual(names(tr.shell_text("exec", script)), ["cat", "node cross.mjs"])

    def test_a_script_that_drives_another_tool_is_named_after_it(self):
        self.assertEqual(tr.js_nested_tool("image((await tools.view_image({path:'/tmp/a.jpg'})).image_url)"), "view_image")
        self.assertEqual(tr.js_nested_tool("text(await tools.exec_command({cmd:`ls`}))"), "")

    def test_escapes_in_a_template_are_undone(self):
        text = tr.shell_text("exec", "await eval(load(''))(`printf 'a\\nb' | wc -l`)")
        self.assertIn("\n", text)


class RepeatTests(unittest.TestCase):
    def test_a_fingerprint_ignores_how_long_the_call_took(self):
        first = 'Script completed\nWall time 1.1 seconds\nOutput:\n{"chunk_id": "c1", "wall_time_seconds": 1.14, "output": "clean"}'
        again = 'Script completed\nWall time 9.4 seconds\nOutput:\n{"chunk_id": "c77", "wall_time_seconds": 9.41, "output": "clean"}'
        other = 'Script completed\nWall time 1.1 seconds\nOutput:\n{"chunk_id": "c1", "wall_time_seconds": 1.14, "output": "dirty"}'
        self.assertEqual(tr.fingerprint(first), tr.fingerprint(again))
        self.assertNotEqual(tr.fingerprint(first), tr.fingerprint(other))
        self.assertEqual(tr.fingerprint(""), "")

    def test_written_files_are_read_off_tools_and_shell(self):
        def call(command="", tool="Bash", path=""):
            return tr.Event("call", 0.0, "s", "/w", tool=tool, command=command, path=path)
        self.assertEqual(tr.written_files(call("echo done >> NOTES.md")), ["NOTES.md"])
        self.assertEqual(tr.written_files(call("cp draft.md /srv/site/index.md && git status")), ["index.md"])
        self.assertEqual(tr.written_files(call("echo x > /tmp/scratch.txt")), [])          # scratch does not count
        self.assertEqual(tr.written_files(call("python3 - <<'EOF'\nprint(1 > 0)\nEOF")), [])  # a `>` inside a script
        self.assertEqual(tr.written_files(call(tool="Edit", path="/w/src/app.py")), ["app.py"])
        self.assertEqual(tr.written_files(call("git status")), [])

    def test_only_a_plain_cat_counts_as_reading_the_whole_file(self):
        def call(command):
            return tr.Event("call", 0.0, "s", "/w", tool="Bash", command=command)
        self.assertEqual(tr.whole_file_read(call("cat NOTES.md")), "NOTES.md")
        self.assertEqual(tr.whole_file_read(call("cd /w && cat notes/NOTES.md")), "NOTES.md")
        self.assertEqual(tr.whole_file_read(call("cat NOTES.md | head -5")), "")
        self.assertEqual(tr.whole_file_read(call("head -20 NOTES.md")), "")
        self.assertEqual(tr.whole_file_read(call("cat a.md b.md")), "")
        self.assertEqual(tr.whole_file_read(call("cat NOTES.md > copy.md")), "")


class TranscriptTests(unittest.TestCase):
    def write(self, lines):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "session.jsonl")
        with open(path, "w") as handle:
            for line in lines:
                handle.write(json.dumps(line) + "\n")
        return path

    def test_claude_code_lines(self):
        path = self.write([
            {"type": "user", "timestamp": "2026-01-01T00:00:00.000Z", "sessionId": "s", "cwd": "/work/a",
             "message": {"role": "user", "content": "do the thing"}},
            {"type": "assistant", "timestamp": "2026-01-01T00:00:05.000Z", "sessionId": "s", "cwd": "/work/a",
             "message": {"id": "m1", "role": "assistant", "usage": {"input_tokens": 10, "cache_read_input_tokens": 900,
                                                                   "cache_creation_input_tokens": 50, "output_tokens": 20},
                         "content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "git status"}}]}},
            {"type": "user", "timestamp": "2026-01-01T00:00:06.000Z", "sessionId": "s", "cwd": "/work/a/sub",
             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "clean",
                                                      "is_error": False}]}},
        ])
        events = list(tr.read_file(tr.Path(path)))
        self.assertEqual([event.kind for event in events], ["prompt", "call", "usage", "result"])
        self.assertEqual(events[1].command, "git status")
        self.assertEqual({event.agent for event in events}, {"/work/a"})     # a later `cd` is the same agent
        self.assertEqual({event.harness for event in events}, {"claude"})
        self.assertEqual(events[2].usage["cache_read"], 900)
        self.assertEqual(len(list(tr.runs(events))), 1)

    def test_standing_context_does_not_start_a_run(self):
        path = self.write([
            {"type": "user", "timestamp": "2026-01-01T00:00:00.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"role": "user", "content": "first task"}},
            {"type": "user", "timestamp": "2026-01-01T00:01:00.000Z", "sessionId": "s", "cwd": "/w", "isCompactSummary": True,
             "message": {"role": "user", "content": "This session is being continued from a previous conversation"}},
            {"type": "user", "timestamp": "2026-01-01T00:02:00.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"role": "user", "content": "<local-command-stdout>Compacted</local-command-stdout>"}},
            {"type": "user", "timestamp": "2026-01-01T00:03:00.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"role": "user", "content": "second task"}},
        ])
        events = list(tr.read_file(tr.Path(path)))
        self.assertEqual([event.kind for event in events], ["prompt", "context", "context", "prompt"])
        self.assertEqual(len(list(tr.runs(events))), 2)

    def test_codex_lines(self):
        path = self.write([
            {"timestamp": "2026-01-01T00:00:00.000Z", "type": "session_meta", "payload": {"id": "c1", "cwd": "/work/b"}},
            {"timestamp": "2026-01-01T00:00:00.500Z", "type": "response_item",
             "payload": {"type": "message", "role": "user",
                         "content": [{"type": "input_text", "text": "# AGENTS.md instructions for /work/b\n\n<INSTRUCTIONS>be kind"}]}},
            {"timestamp": "2026-01-01T00:00:01.000Z", "type": "response_item",
             "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "fix it"}]}},
            {"timestamp": "2026-01-01T00:00:02.000Z", "type": "response_item",
             "payload": {"type": "function_call", "name": "shell", "call_id": "k1",
                         "arguments": json.dumps({"command": ["bash", "-lc", "rm -rf build && make"]})}},
            {"timestamp": "2026-01-01T00:00:03.000Z", "type": "response_item",
             "payload": {"type": "function_call_output", "call_id": "k1",
                         "output": json.dumps({"output": "ok", "metadata": {"exit_code": 2}})}},
            {"timestamp": "2026-01-01T00:00:04.000Z", "type": "event_msg",
             "payload": {"type": "token_count", "info": {"total_token_usage": {
                 "input_tokens": 1000, "cached_input_tokens": 800, "output_tokens": 30}}}},
        ])
        events = list(tr.read_file(tr.Path(path)))
        self.assertEqual([event.kind for event in events], ["context", "prompt", "call", "result", "usage"])
        self.assertEqual(events[2].agent, "/work/b")
        self.assertEqual(events[2].harness, "codex")
        self.assertEqual(tr.call_names(events[2]), ["rm", "make"])
        self.assertEqual(tr.call_effect(events[2]), "change")
        self.assertTrue(events[3].error)
        self.assertEqual(events[4].usage, {"input": 200, "cache_read": 800, "cache_write": 0, "output": 30})

    def test_codex_exec_results(self):
        def result(text):
            path = self.write([
                {"timestamp": "2026-01-01T00:00:00.000Z", "type": "session_meta", "payload": {"id": "c", "cwd": "/w"}},
                {"timestamp": "2026-01-01T00:00:01.000Z", "type": "response_item",
                 "payload": {"type": "custom_tool_call_output", "call_id": "k",
                             "output": [{"type": "input_text", "text": text}]}}])
            return list(tr.read_file(tr.Path(path)))[0]
        self.assertFalse(result("Script completed\nWall time 1 seconds\nOutput:\nfine").error)
        self.assertTrue(result("Script failed\nWall time 1 seconds\nOutput:\nReferenceError").error)
        self.assertTrue(result('Script completed\nWall time 1 seconds\nOutput:\n{"chunk_id":"a","exit_code":1,"output":""}').error)
        self.assertEqual(result("abcd").size, 4)

    def test_only_the_kinds_asked_for_and_only_recent_events(self):
        path = self.write([
            {"type": "user", "timestamp": "2020-01-01T00:00:00.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"role": "user", "content": "old"}},
            {"type": "user", "timestamp": "2026-01-01T00:00:00.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"role": "user", "content": "new"}},
            {"type": "assistant", "timestamp": "2026-01-01T00:00:05.000Z", "sessionId": "s", "cwd": "/w",
             "message": {"id": "m", "role": "assistant", "content": [{"type": "tool_use", "id": "t", "name": "Read",
                                                                     "input": {"file_path": "/w/a"}}]}},
        ])
        cutoff = tr._ts("2025-01-01T00:00:00")
        self.assertEqual([event.text for event in tr.read_file(tr.Path(path), kinds=("prompt",), after=cutoff)], ["new"])
        self.assertEqual([event.kind for event in tr.read_file(tr.Path(path), kinds=("call",))], ["call"])

    def test_agents_can_be_named_by_a_pattern(self):
        name = tr.agent_namer(r"agents/([^/]+)")
        self.assertEqual(name("/srv/agents/kim/work/x"), "kim")
        self.assertEqual(name("/tmp/elsewhere"), "/tmp/elsewhere")
        self.assertEqual(tr.agent_namer()("/work/a"), "/work/a")
        self.assertEqual(tr.short("/work/a/"), "a")


if __name__ == "__main__":
    unittest.main()

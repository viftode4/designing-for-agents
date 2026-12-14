#!/usr/bin/env python3
"""Read Claude Code and Codex session transcripts as one stream of events.

Standard library only, Python 3.9+. Shared by the other scripts in this folder.
Nothing here prints message text or command arguments; the scripts that do say so.

Transcripts live in:
  Claude Code   <config dir>/projects/<working dir>/<session>.jsonl   (config dir is ~/.claude or $CLAUDE_CONFIG_DIR)
  Codex         <home>/sessions/YYYY/MM/DD/rollout-*.jsonl            (home is ~/.codex or $CODEX_HOME)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, Optional


@dataclass
class Event:
    kind: str                      # prompt | context | reply | call | result | usage
    ts: Optional[float]
    session: str
    agent: str                     # the session's working directory: one agent, or one project
    tool: str = ""                 # call: the tool's name
    command: str = ""              # call: shell text, when the tool runs a shell
    call_id: str = ""
    size: int = 0                  # prompt, reply, result: characters
    error: bool = False            # result: the tool reported a failure
    digest: str = ""               # result: a fingerprint of what came back, to tell "the same answer again"
    text: str = ""                 # prompt and context only
    usage: dict = field(default_factory=dict)   # usage: input, cache_read, cache_write, output
    path: str = ""                 # call: the file a file tool touched, when it names one
    harness: str = ""              # "claude" or "codex": which tool wrote the transcript


# Parts of a recorded result that change from run to run although the tool printed the same thing.
VOLATILE = re.compile(r'"(?:duration_seconds|wall_time_seconds|duration_ms)"\s*:\s*[\d.]+|Wall time:? [\d.]+ seconds?'
                      r'|"chunk_id"\s*:\s*"[^"]*"|Chunk ID: \w+|cell ID \w+')


def fingerprint(body: str) -> str:
    """A short fingerprint of a tool result with run times taken out. Two results can be compared without
    keeping their text."""
    return hashlib.sha1(VOLATILE.sub("", body).encode("utf-8", "replace")).hexdigest()[:12] if body else ""


def default_roots() -> list:
    """Where transcripts are when no path is given.

    $CLAUDE_CONFIG_DIR and $CODEX_HOME are honoured. When one of them is set the machine keeps more than
    one profile, so the other tool's default home is not assumed: pass its path to include it.
    """
    claude, codex = os.environ.get("CLAUDE_CONFIG_DIR"), os.environ.get("CODEX_HOME")
    custom = bool(claude or codex)
    candidates = []
    if claude or not custom:
        candidates.append(os.path.join(claude or os.path.expanduser("~/.claude"), "projects"))
    if codex or not custom:
        candidates.append(os.path.join(codex or os.path.expanduser("~/.codex"), "sessions"))
    return [candidate for candidate in candidates if os.path.isdir(candidate)]


def find_files(paths: Iterable[str], days: Optional[float] = None) -> list:
    cutoff = time.time() - days * 86400 if days else None
    found = []
    for raw in paths:
        path = Path(os.path.expanduser(raw))
        candidates = [path] if path.is_file() else path.rglob("*.jsonl") if path.is_dir() else []
        for file in candidates:
            try:
                if cutoff is None or file.stat().st_mtime >= cutoff:
                    found.append(file)
            except OSError:
                continue
    return sorted(set(found))


def _ts(value) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value) / (1000.0 if value > 1e11 else 1.0)
    if not isinstance(value, str) or len(value) < 19:
        return None
    try:
        base = time.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    import calendar
    seconds = calendar.timegm(base)
    fraction = re.match(r"\.(\d+)", value[19:])
    return seconds + (float("0." + fraction.group(1)) if fraction else 0.0)


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") for block in content if isinstance(block, dict)
                       and isinstance(block.get("text"), str))
    return ""


JS_KEYED = re.compile(r"""\b(?:cmd|command)\s*:\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
JS_TEMPLATE = re.compile(r"`((?:[^`\\]|\\.)*)`", re.S)
# A plain string handed to a helper the script stored earlier: `await eval(load("run"))("cd x; make")`.
JS_HELPER_ARGUMENT = re.compile(r"""\)\s*\(\s*(?:load\(\s*(?:"[^"]*"|'[^']*')\s*\)\s*\+\s*)?(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
JS_ESCAPE = re.compile(r"\\(.)", re.S)
JS_CODE = re.compile(r"^\s*(?:async\b|function\b|\(?\s*\w*(?:\s*,\s*\w+(?:\s*=\s*\w+)?)*\s*\)?\s*=>)|\bawait\s+tools\.|\btools\.\w+\(")
JS_NESTED_TOOL = re.compile(r"\btools\.([A-Za-z_][A-Za-z0-9_]*)")


def _js_unescape(literal: str) -> str:
    return JS_ESCAPE.sub(lambda match: {"n": "\n", "t": "\t", "r": ""}.get(match.group(1), match.group(1)), literal)


def js_shell_text(source: str) -> str:
    """Shell text inside JavaScript that drives a shell tool (Codex's `exec` tool).

    The script calls `tools.exec_command({cmd: ...})` itself or through a helper it stored earlier, so the
    shell text sits in template literals, in `cmd:` / `command:` strings, and in strings handed to a stored
    helper. A literal whose first line is JavaScript (a helper being defined) is not shell text, and neither
    is a single word (a helper's name, a file name).
    """
    found = []
    for match in JS_TEMPLATE.finditer(source):
        if not JS_CODE.search(match.group(1).split("\n", 1)[0]):
            found.append(_js_unescape(match.group(1)))
    for pattern in (JS_KEYED, JS_HELPER_ARGUMENT):
        for match in pattern.finditer(source):
            literal = next(group for group in match.groups() if group is not None)
            if pattern is JS_KEYED or (" " in literal.strip() and not JS_CODE.search(literal)):
                found.append(_js_unescape(literal))
    return "\n".join(text for text in found if text.strip())


def js_nested_tool(source: str) -> str:
    """The tool a script calls when it runs no shell: `tools.view_image(...)` -> view_image. "" when none shows."""
    for name in JS_NESTED_TOOL.findall(source):
        if name != "exec_command":
            return name
    return ""


def shell_text(tool: str, arguments) -> str:
    """The shell text a tool call runs, or "" when the tool is not a shell."""
    name = (tool or "").rsplit(".", 1)[-1]
    if isinstance(arguments, str):
        if name in {"exec", "js", "code"} or "exec_command" in arguments:
            return js_shell_text(arguments)
        return arguments if name in {"shell", "bash", "local_shell", "shell_command", "exec_command"} else ""
    if not isinstance(arguments, dict):
        return ""
    if name in {"Bash", "bash", "shell", "local_shell", "local_shell_call", "shell_command", "exec_command",
                "container.exec", "run_terminal_cmd", "terminal"} or "command" in arguments or "cmd" in arguments:
        value = arguments.get("command", arguments.get("cmd"))
        if isinstance(value, list):
            words = [str(word) for word in value]
            if len(words) >= 3 and os.path.basename(words[0]) in {"bash", "sh", "zsh"} and words[1].startswith("-"):
                return words[-1]
            return " ".join(shlex.quote(word) for word in words)
        if isinstance(value, str):
            return value
    return ""


# Text the harness puts in front of the agent that is not a request: instruction files, environment notes,
# the output of a local command, a compaction summary. It is context, and it does not start a run.
CONTEXT_STARTS = ("<environment_context>", "<user_instructions>", "# AGENTS.md instructions", "<INSTRUCTIONS>",
                  "<permissions instructions>", "<skills_instructions>", "<turn_aborted>", "<local-command-stdout>",
                  "<local-command-caveat>", "<system-reminder>")


def _claude_events(record: dict, session: str, agent: str) -> Iterator[Event]:
    kind = record.get("type")
    message = record.get("message") if isinstance(record.get("message"), dict) else {}
    ts = _ts(record.get("timestamp"))
    if kind == "assistant":
        for block in message.get("content") if isinstance(message.get("content"), list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                arguments = block.get("input")
                path = ""
                if isinstance(arguments, dict):
                    path = str(arguments.get("file_path") or arguments.get("path") or arguments.get("notebook_path") or "")
                yield Event("call", ts, session, agent, tool=str(block.get("name") or ""),
                            command=shell_text(block.get("name"), arguments), call_id=str(block.get("id") or ""), path=path)
            elif block.get("type") == "text":
                yield Event("reply", ts, session, agent, size=len(block.get("text") or ""))
        usage = message.get("usage")
        if isinstance(usage, dict) and message.get("id"):
            yield Event("usage", ts, session, agent, call_id=str(message["id"]), usage={
                "input": int(usage.get("input_tokens") or 0),
                "cache_read": int(usage.get("cache_read_input_tokens") or 0),
                "cache_write": int(usage.get("cache_creation_input_tokens") or 0),
                "output": int(usage.get("output_tokens") or 0)})
    elif kind == "user" and not record.get("isMeta"):
        content = message.get("content")
        results = [block for block in content if isinstance(block, dict) and block.get("type") == "tool_result"] \
            if isinstance(content, list) else []
        if results:
            for block in results:
                body = block.get("content")
                body = body if isinstance(body, str) else _text_of(body) if isinstance(body, list) else ""
                yield Event("result", ts, session, agent, call_id=str(block.get("tool_use_id") or ""),
                            size=len(body), error=bool(block.get("is_error")), digest=fingerprint(body))
        else:
            text = _text_of(content)
            if text.strip():
                standing = record.get("isCompactSummary") or text.lstrip().startswith(CONTEXT_STARTS)
                yield Event("context" if standing else "prompt", ts, session, agent, size=len(text), text=text)


EXIT_CODE = re.compile(r'"exit_code"\s*:\s*(-?\d+)')


def _codex_failed(output, body: str) -> bool:
    """True when a Codex tool result records a failure.

    Codex records an exit status only when the tool result carries one. A script that prints just the
    command's output drops it, so for Codex the count of failures is a lower bound.
    """
    if isinstance(output, dict):
        code = (output.get("metadata") or {}).get("exit_code")
        return isinstance(code, int) and code != 0
    head = body[:600]
    if head.startswith("Script failed"):
        return True
    found = EXIT_CODE.search(head)
    return bool(found and found.group(1) != "0")


def _codex_events(record: dict, state: dict) -> Iterator[Event]:
    payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
    ts = _ts(record.get("timestamp"))
    outer, inner = record.get("type"), payload.get("type")
    if outer == "session_meta":
        state["agent"] = str(payload.get("cwd") or state["agent"])
        state["session"] = str(payload.get("id") or state["session"])
        return
    session, agent = state["session"], state["agent"]
    if outer == "response_item":
        if inner == "message":
            text = _text_of(payload.get("content"))
            if payload.get("role") == "user" and text.strip():
                standing = text.lstrip().startswith(CONTEXT_STARTS)
                yield Event("context" if standing else "prompt", ts, session, agent, size=len(text), text=text)
            elif payload.get("role") == "assistant":
                yield Event("reply", ts, session, agent, size=len(text))
        elif inner in {"function_call", "custom_tool_call", "local_shell_call"}:
            tool = str(payload.get("name") or ("local_shell" if inner == "local_shell_call" else ""))
            arguments = payload.get("arguments", payload.get("input", payload.get("action")))
            if isinstance(arguments, str) and arguments.lstrip().startswith("{"):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    pass
            command = shell_text(tool, arguments)
            if tool == "exec" and not command and isinstance(arguments, str):
                tool = js_nested_tool(arguments) or tool      # the script drove another tool, not a shell
            yield Event("call", ts, session, agent, tool=tool, command=command,
                        call_id=str(payload.get("call_id") or payload.get("id") or ""))
        elif inner in {"function_call_output", "custom_tool_call_output", "local_shell_call_output"}:
            output = payload.get("output")
            body = _text_of(output) if isinstance(output, list) else output if isinstance(output, str) else \
                json.dumps(output) if output is not None else ""
            yield Event("result", ts, session, agent, call_id=str(payload.get("call_id") or ""),
                        size=len(body), error=_codex_failed(output, body), digest=fingerprint(body))
    elif outer == "event_msg" and inner == "token_count":
        total = (payload.get("info") or {}).get("total_token_usage") if isinstance(payload.get("info"), dict) else None
        if isinstance(total, dict):
            now = {key: int(total.get(key) or 0) for key in ("input_tokens", "cached_input_tokens", "output_tokens")}
            before = state.get("total") or {key: 0 for key in now}
            delta = {key: now[key] - before[key] for key in now}
            state["total"] = now
            if delta["input_tokens"] > 0 or delta["output_tokens"] > 0:
                state["requests"] = state.get("requests", 0) + 1
                yield Event("usage", ts, session, agent, call_id="%s#%d" % (session, state["requests"]), usage={
                    "input": max(0, delta["input_tokens"] - delta["cached_input_tokens"]),
                    "cache_read": max(0, delta["cached_input_tokens"]), "cache_write": 0,
                    "output": max(0, delta["output_tokens"])})


NEEDLES = {
    "call": ('"tool_use"', '"function_call"', '"custom_tool_call"', '"local_shell_call"'),
    "result": ('"tool_result"', '_call_output"'),
    "usage": ('"usage"', '"token_count"'),
    "prompt": ('"user"',),
    "context": ('"user"',),
    "reply": ('"assistant"',),
}


def since(days: Optional[float]) -> Optional[float]:
    """The earliest event time that `--days N` keeps, or None for no limit."""
    return time.time() - days * 86400 if days else None


def read_file(path: Path, kinds: Optional[Iterable[str]] = None, after: Optional[float] = None) -> Iterator[Event]:
    """Events of one transcript file, in file order.

    `kinds` names the event kinds the caller needs. Lines that cannot hold one of them are skipped
    without being parsed, which matters when a week of transcripts is tens of gigabytes.
    `after` drops events stamped earlier than that time (a session file can be weeks old and still in use).
    """
    session = path.stem
    agent = path.parent.name
    state = {"session": session, "agent": agent}
    wanted = set(kinds) if kinds else None
    needles = tuple(needle for kind in wanted for needle in NEEDLES[kind]) + ('"session_meta"',) if wanted else ()
    try:
        handle = path.open(errors="ignore")
    except OSError:
        return
    with handle:
        for line in handle:
            if not line.startswith("{"):
                continue
            if needles and not any(needle in line for needle in needles):
                if agent == path.parent.name and '"cwd"' in line[:2000]:
                    found = re.search(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)*)"', line[:2000])
                    if found:
                        agent = found.group(1)
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            harness = "codex" if "payload" in record else "claude"
            if harness == "codex":
                events = _codex_events(record, state)
            else:
                cwd = record.get("cwd")
                if isinstance(cwd, str) and cwd and agent == path.parent.name:
                    agent = cwd       # the directory the session started in; a later `cd` is the same agent
                events = _claude_events(record, str(record.get("sessionId") or session), agent)
            for event in events:
                if (wanted is None or event.kind in wanted) and not (after and event.ts and event.ts < after):
                    event.harness = harness
                    yield event


# ---------------------------------------------------------------- commands -> shapes

ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
DURATION = re.compile(r"^\d+(?:\.\d+)?[smhd]?$")
WRAPPERS = {"timeout", "nice", "env", "sudo", "time", "nohup", "setsid", "exec", "command", "stdbuf", "ionice",
            "caffeinate", "xargs", "watch", "doas", "chronic", "unbuffer"}
RUNNERS = {"uv": {"run"}, "uvx": None, "npx": None, "pnpx": None, "bunx": None, "poetry": {"run"}, "pipenv": {"run"},
           "pdm": {"run"}, "hatch": {"run"}, "bundle": {"exec"}, "dotenv": None, "direnv": {"exec"}}
SHELLS = {"bash", "sh", "zsh", "dash", "fish"}
INTERPRETERS = {"python", "python3", "node", "ruby", "perl", "php", "deno", "bun", "Rscript", "lua", "pwsh"}
TWO_LEVEL = {"gh", "docker", "kubectl", "aws", "gcloud", "az", "git", "npm", "pnpm", "yarn", "cargo", "go", "pip", "pip3",
             "uv", "systemctl", "brew", "apt", "apt-get", "terraform", "conda", "helm", "dotnet", "journalctl", "tmux",
             "launchctl", "nix", "bazel", "poetry", "rustup", "gem", "composer", "mvn", "gradle", "make", "just",
             "vercel", "netlify", "fly", "flyctl", "wrangler", "firebase", "heroku", "railway", "surge", "twine",
             "flit", "hatch"}
THREE_LEVEL = {"gh", "docker", "aws", "gcloud", "az", "kubectl"}
# Programs outside this list are named without their subcommand, because their first argument may be data.
# A script adds the user's own programs here when asked to (`--sub NAME`).
HEREDOC = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")


def _segments(command: str) -> list:
    """Split shell text into simple commands. Quoted text stays whole; heredoc bodies are dropped."""
    lines, kept, waiting = command.split("\n"), [], None
    for line in lines:
        if waiting is not None:
            if line.strip() == waiting:
                waiting = None
            continue
        match = HEREDOC.search(line)
        if match and "<<<" not in line:
            waiting = match.group(1)
        kept.append(line)
    text = "\n".join(kept)
    parts, current, quote, index = [], [], None, 0
    while index < len(text):
        char = text[index]
        if quote:
            current.append(char)
            if char == "\\" and quote == '"' and index + 1 < len(text):
                current.append(text[index + 1])
                index += 1
            elif char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            current.append(char)
        elif char == "\\" and index + 1 < len(text):
            current.append(text[index + 1] if text[index + 1] != "\n" else " ")
            index += 1
        elif text.startswith(("&&", "||"), index):
            parts.append("".join(current))
            current = []
            index += 1
        elif char == "&" and ((current and current[-1] in "<>") or text.startswith("&>", index)):
            current.append(char)          # part of a redirection (2>&1, &>file), not a separator
        elif char == "(" and current and current[-1] == "=":
            # NAME=( ... ) is an array assignment: its words are data, not a command.
            depth, index = 1, index + 1
            while index < len(text) and depth:
                depth += (text[index] == "(") - (text[index] == ")")
                index += 1
            current.append("x")
            continue
        elif char == "{" and index + 1 < len(text) and not text[index + 1].isspace():
            # {a,b} and ${name} are words; only `{ list; }` groups commands.
            depth, begin = 1, index
            index += 1
            while index < len(text) and depth and text[index] not in "\n":
                depth += (text[index] == "{") - (text[index] == "}")
                index += 1
            current.append(text[begin:index])
            continue
        elif char in ";|\n&" or text.startswith("$(", index) or char in "()`{}":
            if text.startswith("$(", index):
                index += 1
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


REDIRECTION = re.compile(r"^\d*(?:>>?|<<?<?|&>>?|>&|<&)")


def _words(segment: str) -> list:
    try:
        words = shlex.split(segment, comments=True)
    except ValueError:
        words = segment.split()
    kept, skip = [], False
    for word in words:
        if skip:
            skip = False
            continue
        match = REDIRECTION.match(word)
        if match:
            skip = match.end() == len(word)    # a bare operator: its target is the next word
            continue
        kept.append(word)
    return kept


KEYWORDS_BEFORE_A_COMMAND = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "("}
KEYWORDS_ALONE = {"for", "done", "fi", "esac", "case", "select", "function", "in", "}", ")", "[", "[[", "((", "test"}


def _strip_wrappers(words: list, stripped: Optional[list] = None) -> list:
    """The words of the command a wrapper runs. Names of the wrappers taken off are added to `stripped`."""
    while words:
        head = words[0]
        if ASSIGNMENT.match(head) or head in KEYWORDS_BEFORE_A_COMMAND:
            words = words[1:]
            continue
        if head in KEYWORDS_ALONE:
            return []                 # a loop header or a condition: nothing is run by this part
        base = os.path.basename(head)
        if base in WRAPPERS:
            if stripped is not None:
                stripped.append(base)
            words = words[1:]
            while words and (words[0].startswith("-") or DURATION.match(words[0]) or ASSIGNMENT.match(words[0])):
                # A flag such as `sudo -u NAME` or `nice -n 5` takes the next word as its value.
                takes_value = words[0] in {"-u", "-n", "-g", "-k", "-s", "-C", "-c", "-I", "-P", "-L"} and base != "env"
                words = words[2:] if takes_value and len(words) > 1 else words[1:]
            continue
        if base in RUNNERS:
            verbs = RUNNERS[base]
            rest = words[1:]
            if verbs is not None:
                if not rest or rest[0] not in verbs:
                    return words          # `uv pip install`, `poetry add`: the runner is itself the command
                rest = rest[1:]
            while rest and rest[0].startswith("-"):
                takes_value = rest[0] in {"--with", "--python", "-p", "--project", "--from", "--directory", "--package"}
                rest = rest[2:] if takes_value and len(rest) > 1 else rest[1:]
            if not rest:
                return words
            words = rest
            continue
        break
    return words


FUNCTION_DEFINITION = re.compile(r"(?:\bfunction\s+)?\b([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*(?=\{)")
COMMAND_NAME = re.compile(r"(?=.*[A-Za-z])[A-Za-z0-9_][A-Za-z0-9_.+\-]*")


def shapes(command: str, depth: int = 0, wrappers: bool = False) -> list:
    """Each simple command in `command` as (shape, words). The shape is the program and its subcommand, no arguments.

    `git -C repo commit -m x` -> "git commit";  `python3 bin/tool --flag` -> "python3 tool";
    `bash -lc "slime tell a b"` -> "slime tell". Wrappers (`timeout 30 x`, `nohup x`) name the command they
    run; with `wrappers` they are listed as commands of their own as well.
    """
    found = []
    if not command or depth > 3:
        return found
    # `name() { ...; }` defines a shell function: its body is read as commands, the name is not one.
    own = set(FUNCTION_DEFINITION.findall(command))
    if own:
        command = FUNCTION_DEFINITION.sub(" ", command)
    for segment in _segments(command):
        taken = []
        words = _strip_wrappers(_words(segment), taken)
        if wrappers:
            found.extend((name, [name]) for name in taken)
        if not words or words[0] in own:
            continue
        program = os.path.basename(words[0])
        if not COMMAND_NAME.fullmatch(program) or not re.match(r"[A-Za-z0-9_./~]", words[0]):
            continue                  # a fragment of data or code, not something that was run
        rest = words[1:]
        if program in SHELLS:
            script = None
            for position, word in enumerate(rest):
                if word.startswith("-") and "c" in word[1:] and not word.startswith("--") and position + 1 < len(rest):
                    script = rest[position + 1]
                    break
            if script is not None:
                found.extend(shapes(script, depth + 1, wrappers))
                continue
            target = next((word for word in rest if not word.startswith("-")), "")
            found.append((program + (" " + os.path.basename(target) if target else ""), words))
            continue
        if program in INTERPRETERS:
            if rest and rest[0] in {"-c", "-e", "-"}:
                found.append((program + " " + rest[0], words))
            elif rest and rest[0] == "-m" and len(rest) > 1:
                found.append((program + " -m " + rest[1], words))
            else:
                target = next((word for word in rest if not word.startswith("-")), "")
                found.append((program + (" " + os.path.basename(target) if target else ""), words))
            continue
        if program in TWO_LEVEL:
            subs, skip = [], False
            for word in rest:
                if skip:
                    skip = False
                    continue
                if word.startswith("-"):
                    skip = word in {"-C", "-c", "--git-dir", "--work-tree", "-R", "--repo", "-n", "--namespace",
                                    "--context", "--profile", "--region", "-f", "--file", "--project", "--directory"}
                    continue
                subs.append(word)
                if len(subs) >= (2 if program in THREE_LEVEL else 1):
                    break
            safe = []
            for sub in subs:                  # keep the leading words that are plainly subcommands, drop data
                if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_:-]{0,24}", sub):
                    break
                safe.append(sub)
            found.append((" ".join([program] + safe), words))
            continue
        found.append((program, words))
    return found


# ---------------------------------------------------------------- what did a call do?
#
# Four answers, from strongest to weakest:
#   deliver   handed something to someone or something outside the session: a commit, a push, a pull request
#             or comment, a message, a spawned agent, a publish, a deploy, an HTTP request that sends data
#   change    wrote, moved or deleted something that lasts, without handing it over: a file edit, an install
#   read      every command in the call is a known reader
#   unknown   anything else: your own scripts, build tools, an interpreter running a file, and writes that
#             land only in a temporary directory or in the agent's own notes
# The judgement is conservative: a guess is never "read", and a write nobody can place is never "change".

READ_ONLY = {"cat", "ls", "head", "tail", "grep", "rg", "ag", "wc", "pwd", "date", "free", "df", "du", "true", "false",
             "sleep", "echo", "printf", "jq", "yq", "find", "fd", "stat", "uptime", "ps", "pgrep", "which", "type", "nproc",
             "diff", "cmp", "sort", "uniq", "cut", "tr", "basename", "dirname", "realpath", "readlink", "file", "test",
             "nvidia-smi", "tree", "less", "more", "env", "printenv", "whoami", "id", "hostname", "uname",
             "column", "awk", "xxd", "hexdump", "strings", "md5sum", "sha256sum", "shasum", "cksum", "lsof", "top",
             "htop", "vmstat", "iostat", "seq", "expr", "bc", "nl", "tac", "rev", "comm", "paste", "fold", "man",
             "tldr", "lsblk", "mount", "ss", "netstat", "dig", "nslookup", "ping", "host"}
SKIPPED = {"cd", "export", "set", "source", ".", "unset", "pushd", "popd", "alias", "shopt", "ulimit", "umask", "wait",
           "trap", "local", "declare", "readonly", "return", "exit", "break", "continue", "read", "shift", ":"}
CHANGING = {"cp", "mv", "mkdir", "touch", "rm", "rmdir", "tee", "ln", "install", "chmod", "chown", "apply_patch", "patch",
            "rsync", "scp", "dd", "truncate", "kill", "pkill", "killall", "systemd-run", "crontab", "at", "mkfifo",
            "shred", "reboot", "shutdown"}
MAILERS = {"mail", "mailx", "sendmail", "mutt", "msmtp"}
GIT_READ = {"status", "log", "diff", "show", "fetch", "rev-parse", "ls-files", "blame", "grep", "describe", "ls-remote",
            "cat-file", "shortlog", "reflog", "rev-list", "merge-base", "name-rev", "ls-tree", "version", "help",
            "check-ignore", "for-each-ref", "symbolic-ref"}
GIT_DELIVER = {"commit", "push", "merge", "cherry-pick", "revert", "am"}
GIT_CHANGE = {"add", "checkout", "switch", "apply", "reset", "restore", "rm", "mv", "clean", "init", "clone", "pull",
              "rebase", "submodule", "gc", "prune", "bisect"}
GH_READ = {"view", "list", "checks", "diff", "status", "search", "auth", "browse", "watch"}
GH_WRITE = {"create", "comment", "review", "merge", "close", "edit", "reopen", "ready", "upload", "delete", "fork",
            "sync", "rerun", "run", "cancel", "enable", "disable", "lock", "unlock", "pin", "unpin", "transfer",
            "rename", "archive", "set", "add", "remove", "develop"}
PUBLISHERS = {"npm", "pnpm", "yarn", "cargo", "gem", "twine", "poetry", "uv", "flit", "hatch"}
DEPLOYERS = {"vercel", "netlify", "fly", "flyctl", "wrangler", "firebase", "heroku", "railway", "surge"}
PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "pip", "pip3", "uv", "cargo", "brew", "apt", "apt-get", "conda", "gem"}
SEND_FLAGS = {"-X", "--request", "-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "-F", "--form",
              "--form-string", "-T", "--upload-file", "--json"}
FILE_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch", "str_replace_editor", "str_replace_based_edit_tool",
                    "create_file", "write_file", "edit_file", "replace_in_file", "insert_edit_into_file"}
HANDOVER_TOOLS = {"Agent", "Task", "spawn_agent", "followup_task", "SendMessage", "send_message", "dispatch_agent",
                  "SendUserFile", "PushNotification", "send_message_to_user_async", "SendToProject"}
READ_TOOLS = {"Read", "Glob", "Grep", "LS", "ToolSearch", "TodoWrite", "TodoRead", "TaskOutput", "TaskList", "TaskGet",
              "Skill", "view_image", "update_plan", "wait", "wait_agent", "list_agents", "sleep", "WebSearch", "WebFetch",
              "read_file", "list_dir", "grep_search", "file_search", "codebase_search", "view", "BashOutput", "Monitor",
              "ListAgents", "ScheduleWakeup", "ReadNotifications", "web_search", "web_fetch", "list_files",
              "search_files", "AskUserQuestion", "request_user_input_async", "web__run", "get_goal"}
# For tools this file has never heard of (MCP servers, your own): judge by the verb in the name.
TOOL_DELIVERS = re.compile(r"(?:^|[_.\-])(send|post|publish|submit|reply|comment|create|merge|deploy|upload|forward|share)(?:[_.\-]|$)")
TOOL_CHANGES = re.compile(r"(?:^|[_.\-])(update|delete|write|edit|set|remove|trash|label|pin|resolve|apply|move|rename)(?:[_.\-]|$)")
TOOL_READS = re.compile(r"(?:^|[_.\-])(get|list|read|search|query|fetch|find|view|describe|whoami|status|download|check)(?:[_.\-]|$)")

REDIRECT = re.compile(r"(?<![0-9&>])(?:>>?|&>>?)\s*(?!&[0-9])([^\s&|;>]+)")
SCRATCH = re.compile(r"^(?:/tmp|/var/tmp|/private/tmp|/private/var/folders|/var/folders|/dev/shm|/dev/null|"
                     r"\$\{?TMPDIR\}?|\$TMP\b)(?:/|$)")
TARGET_IS_LAST = {"cp", "mv", "ln", "install", "rsync", "scp"}
TARGETS_ARE_ALL = {"mkdir", "touch", "rm", "rmdir", "tee", "truncate", "mkfifo", "shred"}
TARGETS_AFTER_FIRST = {"chmod", "chown"}
ORDER = {"deliver": 3, "change": 2, "unknown": 1, "read": 0}


class Judge:
    """How calls are judged, with the caller's own knowledge added.

    deliver, change, read: compiled regular expressions for the caller's own commands. Each is matched against
    a command's first three words (`mytool send`), or against "tool:<name>" for tools that are not a shell.
    notes: a regular expression for the agent's own notes (a handoff file, a memory file). Writing there is
    housekeeping, so it does not count as a change.
    """

    def __init__(self, deliver=None, change=None, read=None, notes=None):
        self.deliver, self.change, self.read, self.notes = (re.compile(item) if isinstance(item, str) and item else item
                                                            for item in (deliver, change, read, notes))

    def taught(self, text: str) -> Optional[str]:
        for effect in ("deliver", "change", "read"):
            pattern = getattr(self, effect)
            if pattern and pattern.search(text):
                return effect
        return None

    def lasting(self, target: str) -> bool:
        """False for a path that is scratch, or one of the agent's own notes."""
        return not (SCRATCH.match(target) or (self.notes and self.notes.search(target)))


PLAIN = Judge()


def _targets(program: str, words: list) -> Optional[list]:
    """The paths a file command writes to, or None when this is not a command whose targets can be read off."""
    plain = [word for word in words[1:] if not word.startswith("-")]
    if program in TARGET_IS_LAST:
        return plain[-1:]
    if program in TARGETS_ARE_ALL:
        return plain
    if program in TARGETS_AFTER_FIRST:
        return plain[1:]
    return None


def _strip_quotes(text: str) -> str:
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", "''", text)


def _strip_heredocs(text: str) -> str:
    """Drop heredoc bodies: a `>` inside a script that is fed to an interpreter is not a shell redirect."""
    kept, waiting = [], None
    for line in text.split("\n"):
        if waiting is not None:
            if line.strip() == waiting:
                waiting = None
            continue
        match = HEREDOC.search(line)
        if match and "<<<" not in line:
            waiting = match.group(1)
        kept.append(line)
    return "\n".join(kept)


def _one_command(shape: str, words: list, judge: Judge) -> Optional[str]:
    """The effect of one simple command, or None for shell housekeeping that has none."""
    parts = shape.split(" ")
    program, sub = parts[0], parts[1] if len(parts) > 1 else ""
    if program in SKIPPED or (program in WRAPPERS and len(words) == 1):
        return None
    taught = judge.taught(" ".join([os.path.basename(words[0])] + words[1:3]))
    if taught:
        return taught
    if program in CHANGING:
        targets = _targets(program, words)
        if targets is not None and targets and not any(judge.lasting(target) for target in targets):
            return "unknown"
        return "change"
    if program in MAILERS:
        return "deliver"
    if program == "git":
        return "deliver" if sub in GIT_DELIVER else "change" if sub in GIT_CHANGE else "read" if sub in GIT_READ else "unknown"
    if program == "gh":
        verb = parts[2] if len(parts) > 2 else ""
        if sub == "api":
            return "deliver" if any(word in SEND_FLAGS | {"--method", "-f", "--field", "--raw-field", "--input"}
                                    for word in words) else "read"
        if verb in GH_WRITE or sub in {"fork", "sync"}:
            return "deliver"
        return "read" if verb in GH_READ or sub in GH_READ else "unknown"
    if program == "curl":
        if any(word in SEND_FLAGS for word in words):
            return "deliver"
        return "unknown" if any(word in {"-o", "--output", "-O", "--remote-name"} for word in words) else "read"
    if program == "sed":
        if not any(word.startswith("-i") or word == "--in-place" for word in words):
            return "read"
        files = [word for word in words[1:] if not word.startswith("-")][1:]
        return "change" if not files or any(judge.lasting(name) for name in files) else "unknown"
    if program in PUBLISHERS and sub in {"publish", "upload"}:
        return "deliver"
    if program in DEPLOYERS:
        return "deliver" if sub in {"deploy", "publish", "up", "release", "launch"} else "unknown"
    if program == "docker":
        return "deliver" if sub == "push" else "read" if sub in {"ps", "images", "logs", "inspect", "top", "version",
                                                                 "info", "stats", "events"} else "unknown" if not sub else "change"
    if program == "kubectl":
        return "deliver" if sub in {"apply", "create", "delete", "replace", "patch", "rollout", "scale"} else \
            "read" if sub in {"get", "describe", "logs", "top", "version", "config", "explain"} else "unknown"
    if program in {"helm", "terraform"}:
        return "deliver" if sub in {"install", "upgrade", "uninstall", "rollback", "apply", "destroy"} else "unknown"
    if program in {"systemctl", "launchctl"}:
        return "change" if sub in {"start", "stop", "restart", "enable", "disable", "kill", "reload", "daemon-reload",
                                   "load", "unload", "bootstrap", "bootout", "kickstart"} else \
            "read" if sub in {"status", "is-active", "is-enabled", "list-units", "list-timers", "show", "cat", "list",
                              "print"} else "unknown"
    if program in PACKAGE_MANAGERS:
        return "change" if sub in {"install", "add", "remove", "uninstall", "update", "upgrade", "sync", "i", "ci",
                                   "link"} else \
            "read" if sub in {"list", "ls", "show", "view", "info", "search", "outdated", "tree", "config", "freeze",
                              "check", "audit", "why", "metadata"} else "unknown"
    return "read" if program in READ_ONLY else "unknown"


def command_effect(command: str, judge: Judge = PLAIN) -> str:
    """"deliver", "change", "read" or "unknown" for one shell command line: the strongest effect in it."""
    if not command or not command.strip():
        return "unknown"
    seen = [effect for effect in (_one_command(shape, words, judge) for shape, words in shapes(command)) if effect]
    best = max(seen, key=ORDER.get) if seen else "unknown"
    if ORDER[best] >= ORDER["change"]:
        return best
    targets = REDIRECT.findall(_strip_quotes(_strip_heredocs(command)))
    if any(judge.lasting(target) for target in targets):
        return "change"
    if targets:
        return "unknown"              # wrote only a scratch file, or the agent's own notes
    return "read" if seen and all(effect == "read" for effect in seen) else "unknown"


def call_effect(event: Event, judge: Judge = PLAIN) -> str:
    """"deliver", "change", "read" or "unknown" for one tool call."""
    if event.command:
        return command_effect(event.command, judge)
    name = event.tool.rsplit(".", 1)[-1]
    taught = judge.taught("tool:" + event.tool)
    if taught:
        return taught
    if name in FILE_WRITE_TOOLS:
        return "change" if not event.path or judge.lasting(event.path) else "unknown"
    if name in HANDOVER_TOOLS:
        return "deliver"
    if name in READ_TOOLS:
        return "read"
    verb = name.rsplit("__", 1)[-1].lower()
    return "deliver" if TOOL_DELIVERS.search(verb) else "change" if TOOL_CHANGES.search(verb) else \
        "read" if TOOL_READS.search(verb) else "unknown"


def written_files(event: Event) -> list:
    """The names (last path part) of the files a call writes: a file tool's path, the targets of shell
    redirects, and the targets of cp, mv, tee and the like. Scratch files are left out."""
    if event.command:
        targets = REDIRECT.findall(_strip_quotes(_strip_heredocs(event.command)))
        for shape, words in shapes(event.command):
            program = shape.split(" ", 1)[0]
            if program in CHANGING:
                targets += _targets(program, words) or []
        names = [os.path.basename(target.strip("'\"").rstrip("/")) for target in targets if not SCRATCH.match(target)]
        return [name for name in names if name]
    if event.tool.rsplit(".", 1)[-1] in FILE_WRITE_TOOLS and event.path and not SCRATCH.match(event.path):
        return [os.path.basename(event.path)]
    return []


def whole_file_read(event: Event) -> str:
    """The file's name when a call does nothing but print one whole file (`cat FILE`, perhaps after a cd).
    Empty for anything else: `head`, a pipe or a file tool may show only part of the file."""
    if not event.command or REDIRECT.search(_strip_quotes(_strip_heredocs(event.command))):
        return ""
    found = [(shape, words) for shape, words in shapes(event.command) if shape.split(" ", 1)[0] not in SKIPPED]
    if len(found) != 1 or found[0][0].split(" ", 1)[0] != "cat":
        return ""
    plain = [word for word in found[0][1][1:] if not word.startswith("-")]
    return os.path.basename(plain[0]) if len(plain) == 1 else ""


def call_names(event: Event, wrappers: bool = False) -> list:
    """What a call used, as names with no arguments: shell command shapes, or "tool:<name>" for other tools.

    Shell housekeeping (`cd`, `export`, `set`, `source` ...) is left out: it says nothing about what was used.
    """
    if event.command:
        return [shape for shape, _ in shapes(event.command, wrappers=wrappers) if shape.split(" ", 1)[0] not in SKIPPED]
    return ["tool:" + event.tool] if event.tool else []


def agent_namer(pattern: Optional[str] = None):
    """A function from a session's working directory to the agent's name.

    With no pattern an agent is a distinct working directory, shown by its last part. With a pattern (a regular
    expression, first group = the name) sessions started anywhere under one agent's tree count as that agent:
    `--agent 'agents/([^/]+)'` turns /srv/agents/kim/work/x into kim.
    """
    compiled = re.compile(pattern) if pattern else None

    def name(directory: str) -> str:
        if compiled:
            found = compiled.search(directory)
            if found:
                return found.group(1) if found.groups() else found.group(0)
        return directory

    return name


def short(agent: str) -> str:
    """An agent's name for a table: the last part of a directory, or the name itself."""
    return os.path.basename(agent.rstrip("/")) or agent


def runs(events: Iterable[Event]) -> Iterator[list]:
    """Split one session's events into runs. A run starts at a prompt and holds everything up to the next one.

    For an interactive session a run is one user turn. For a scheduled agent it is one wake, or one message
    delivered into a wake.
    """
    current = []
    for event in events:
        if event.kind == "prompt" and current:
            yield current
            current = []
        current.append(event)
    if current:
        yield current


def median(values):
    ordered = sorted(values)
    if not ordered:
        return 0
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))] if ordered else 0

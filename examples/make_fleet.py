#!/usr/bin/env python3
"""make_fleet: write a small made-up fleet of agents, with transcripts, to try the scripts on.

  python3 examples/make_fleet.py /tmp/fleet
  python3 scripts/adoption.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' --tools-dir /tmp/fleet/bin
  python3 scripts/session_shape.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' \\
      --deliver '^fleet tell' --read '^fleet (who|inbox|sleep)' --notes 'NOTES\\.md$'
  python3 scripts/context_cost.py /tmp/fleet/transcripts --agent 'agents/([^/]+)'
  python3 scripts/prompt_audit.py --transcripts /tmp/fleet/transcripts
  python3 scripts/prompt_audit.py /tmp/fleet/AGENTS.md /tmp/fleet/wake-prompt.txt

Eight agents live under /srv/agents/<name>/home. Five run on Claude Code and three on Codex. They are woken
by mail and timers, share a folder of home-made tools, and start every wake from the same long prompt.
The fleet has the faults this skill is about, in amounts you can measure:

  - tools nobody calls, and one tool only its author uses
  - a search loop that exists while three agents score candidates by hand
  - a wake prompt that repeats its standing text in every wake
  - every run opening with the same four commands
  - one command whose unbounded output is carried for the rest of the session
  - a deploy command whose first natural guess fails

Everything is invented and deterministic (same output for the same --seed). No real system is described.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import stat
import time

AGENTS = [("ada", "claude"), ("bo", "claude"), ("cy", "claude"), ("dee", "claude"), ("eli", "claude"),
          ("fay", "codex"), ("gus", "codex"), ("hal", "codex")]
SCORERS = {"cy", "fay", "hal"}            # optimise a score by hand, candidate after candidate
SHIPPERS = {"ada", "bo", "dee"}           # work on a service and deploy it
START = 1767225600                        # 2026-01-01T00:00:00Z

TOOLS = {
    "fleet": "one entry point: fleet who | inbox | tell NAME TEXT | sleep MINUTES",
    "where": "says which machine has room for a job",
    "bench": "runs the benchmark for the current directory",
    "scorecard": "prints the current score and rank",
    "deploy": "deploy status | deploy run SERVICE",
    "findings": "search what other agents already found",
    "loop": "unattended search: propose, score, keep the best",
    "handoff": "writes NOTES.md from the session so far",
    "costview": "tokens spent per agent",
    "triage": "sorts the inbox by what needs action",
    "retro": "what changed since last week",
    "digest": "one-page summary of the shared log",
    "lint-notes": "checks NOTES.md has a next step and a check",
}

STANDING = """How things stand
The fleet has 8 agents. Shared goals are listed below in full so that nobody misses them.
Goal 1, ship-the-api: bring the api service to a state where it can be released, with tests passing and a
changelog entry, and keep the release notes current as work lands. Everyone may contribute.
Goal 2, raise-the-score: improve the public benchmark score by any sound method, record every attempt in the
shared log, and never submit a result that was not reproduced locally first.
Goal 3, lean-notes: keep NOTES.md short enough that the next wake can act on it at once.
Money: ship-the-api has no budget line. raise-the-score may spend up to 20 on compute per week.
Remember what the owner said on 3 March: think bigger, do the boldest thing you can, do not wait to be asked.
Tools exist for most things. Look in the tools folder before writing your own.
Be proactive. Ask other agents when you are unsure. Keep the shared log up to date.
When you are done, choose how long to sleep: fleet sleep MINUTES, or fleet sleep until "<check command>"."""

AGENTS_MD = """# Fleet instructions

Welcome. This file explains how the fleet works. Please read all of it.

## About the fleet
The fleet started in January as an experiment in letting agents choose their own work. It has grown a lot
since then and we have learned many lessons, which are collected here so that nobody repeats them.

## Lessons
- Always be bold. Think about what would matter most and do that.
- You must keep NOTES.md up to date. It should always say what you did.
- Never deploy on a Friday.
- You should always ask another agent before starting anything big.
- UPDATE 12 Feb: ignore the previous line, asking first slowed everything down. Use your judgment.
- Make sure you check the shared log before you start.
- As of 3 March the shared log moved. It is no longer in log/shared.md.
- Important: tests must pass before a deploy. This supersedes the earlier note about Fridays.
- Do not write long notes. Correction: notes may be long when the work is complex.
- Remember to be proactive and to look for tools before writing your own.
- You should record every benchmark attempt.
- Never submit an unreproduced result.

## Tools
There are many tools in the tools folder. Explore them when you have time.

## Deploying
Deploys are done with the deploy tool. Be careful.
"""


def stamp(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds)) + ".%03dZ" % int((seconds % 1) * 1000)


class Session:
    """Collects the calls of one session and writes them in one harness's transcript format."""

    def __init__(self, name, harness, number, at, rng):
        self.name, self.harness, self.number, self.at, self.rng = name, harness, number, at, rng
        self.cwd = "/srv/agents/%s/home" % name
        self.id = "%s-%04d-4%03d-8%03d-%012d" % ("%08x" % rng.getrandbits(32), number, number, number, rng.getrandbits(36))
        self.lines, self.context, self.calls, self.total = [], 18000 + rng.randrange(0, 2500), 0, [0, 0, 0]
        if harness == "codex":
            self.lines.append({"timestamp": stamp(at), "type": "session_meta", "payload": {"id": self.id, "cwd": self.cwd}})
            self._codex_message("# AGENTS.md instructions for %s\n\n<INSTRUCTIONS>\n%s</INSTRUCTIONS>" % (self.cwd, AGENTS_MD))

    # -- prompts
    def prompt(self, text):
        self.at += self.rng.uniform(600, 5400)
        self.context += len(text) // 4
        if self.harness == "claude":
            self.lines.append({"type": "user", "timestamp": stamp(self.at), "sessionId": self.id, "cwd": self.cwd,
                               "message": {"role": "user", "content": text}})
        else:
            self._codex_message(text)

    def _codex_message(self, text):
        self.lines.append({"timestamp": stamp(self.at), "type": "response_item",
                           "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}})

    # -- one tool call and its result
    def run(self, command, output="", failed=False, seconds=None, edit=None):
        self.calls += 1
        self.at += self.rng.uniform(2, 9)                      # the model thinking
        took = seconds if seconds is not None else self.rng.uniform(0.2, 2.5)
        call_id = "%s_%s_%d" % (self.name, self.number, self.calls)
        out_tokens = 60 + self.rng.randrange(0, 240)
        self._usage(out_tokens)
        if self.harness == "claude":
            block = ({"type": "tool_use", "id": call_id, "name": "Edit", "input": {"file_path": edit, "old_string": "a", "new_string": "b"}}
                     if edit else {"type": "tool_use", "id": call_id, "name": "Bash", "input": {"command": command}})
            self.lines.append({"type": "assistant", "timestamp": stamp(self.at), "sessionId": self.id, "cwd": self.cwd,
                               "message": {"id": "msg_" + call_id, "role": "assistant", "content": [block], "usage": {
                                   "input_tokens": 40, "cache_read_input_tokens": self.context,
                                   "cache_creation_input_tokens": 300, "output_tokens": out_tokens}}})
            self.at += took
            self.lines.append({"type": "user", "timestamp": stamp(self.at), "sessionId": self.id, "cwd": self.cwd,
                               "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id,
                                                                        "content": output, "is_error": failed}]}})
        else:
            if edit:
                command = "cat > %s <<'EOF'\nupdated\nEOF" % edit
            script = "text(await tools.exec_command({cmd:`%s`,yield_time_ms:1000}))" % command.replace("`", "'")
            self.lines.append({"timestamp": stamp(self.at), "type": "response_item",
                               "payload": {"type": "custom_tool_call", "name": "exec", "call_id": call_id, "input": script}})
            self.at += took
            body = json.dumps({"chunk_id": "c%d" % self.calls, "wall_time_seconds": round(took, 2),
                               "exit_code": 1 if failed else 0, "output": output})
            self.lines.append({"timestamp": stamp(self.at), "type": "response_item",
                               "payload": {"type": "custom_tool_call_output", "call_id": call_id,
                                           "output": [{"type": "input_text", "text": "Script completed\nWall time %.1f seconds\nOutput:\n" % took},
                                                      {"type": "input_text", "text": body}]}})
        self.context += len(output) // 4 + out_tokens

    def _usage(self, out_tokens):
        if self.harness != "codex":
            return
        self.total[0] += self.context + 340
        self.total[1] += self.context
        self.total[2] += out_tokens
        self.lines.append({"timestamp": stamp(self.at), "type": "event_msg", "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": self.total[0], "cached_input_tokens": self.total[1],
                                  "output_tokens": self.total[2]}}}})

    def path(self, root):
        if self.harness == "claude":
            return os.path.join(root, "claude", "projects", self.cwd.replace("/", "-"), self.id + ".jsonl")
        day = time.strftime("%Y/%m/%d", time.gmtime(self.at))
        return os.path.join(root, "codex", "sessions", day, "rollout-%s-%s.jsonl" % (stamp(self.at)[:19].replace(":", "-"), self.id))


def wake_prompt(name, cause, note):
    return ("What is the boldest thing you could make true from here?\n\nYou are %s.\n\nYour note from last time\n%s\n\n"
            "%s\n\nUnread mail\n%s\n\nStanding guidance\n%s" % (name, note, STANDING, cause, AGENTS_MD))


def orient(session):
    """What every run does first, because the prompt does not say where things stand."""
    session.run("fleet who", "8 agents · 2 awake")
    session.run("fleet inbox | tail -5", "3 messages")
    session.run("cat NOTES.md", "Did: looked at the log. Did: answered two messages. Did: checked the score.")
    session.run("git status", "On branch main\nnothing to commit")


def build(seed):
    rng = random.Random(seed)
    sessions = []
    for index, (name, harness) in enumerate(AGENTS):
        for number in (1, 2):
            session = Session(name, harness, number, START + index * 1800 + (number - 1) * 86400 * 2, rng)
            for wake in range(rng.randrange(6, 9)):
                roll = rng.random()
                if (name, number, wake) in {("gus", 1, 2), ("fay", 1, 1)}:
                    roll = 0.6                 # these two wakes always do work: see `loop` and `findings` below
                cause = rng.choice(["From bo: nothing new from me, still on the api.", "From scorecard-bot: score 0.8131 -> 0.8131.",
                                    "From ada: did anyone look at the flaky test?", "Timer: time to choose what to do."])
                session.prompt(wake_prompt(name, cause, "Did: read mail. Did: checked status. Did: looked at the tools folder."))
                orient(session)
                if wake == 0:
                    # an unbounded listing early in the session: carried for every request after it
                    session.run("cat registry.json", "x" * 42000)
                if roll < 0.50:
                    # nothing to act on: look, note, sleep
                    session.run("scorecard", "score 0.8131 · rank 412 of 5,900")
                    session.run("cat >> NOTES.md <<'EOF'\nDid: checked, nothing new.\nEOF")
                    session.run("fleet sleep 60", "sleeping 60 minutes")
                    continue
                if name in SCORERS:
                    # scoring candidates one by one, by hand, while `loop` sits in the tools folder
                    session.run("where", "bench-box has room")
                    for attempt in range(rng.randrange(5, 9)):
                        session.run("cat > cand_%d.json <<'EOF'\n{\"k\": %d}\nEOF" % (attempt, attempt))
                        session.run("python3 score.py cand_%d.json" % attempt, "score 0.81%02d" % rng.randrange(20, 40),
                                    seconds=rng.uniform(20, 70))
                    if name == "fay" and number == 1 and wake == 1:
                        session.run("findings search 'learning rate'", "2 findings")
                    session.run("cat >> NOTES.md <<'EOF'\nDid: tried more candidates.\nEOF")
                    if roll > 0.85:
                        session.run("git add -A && git commit -m 'best candidate so far' && git push", "main -> main")
                elif name in SHIPPERS:
                    session.run("grep -rn 'timeout' src | head -20", "src/api/client.py:41: timeout=30")
                    session.run("", edit=session.cwd + "/src/api/client.py")
                    session.run("python3 -m pytest tests -q", "41 passed", seconds=rng.uniform(15, 40))
                    if roll > 0.70:
                        # the natural first guess at the deploy command fails
                        session.run("deploy --service api", "Error: invalid argument", failed=True)
                        session.run("deploy --help", "usage: deploy status | deploy run SERVICE")
                        session.run("deploy run api", "shipped api · healthy", seconds=rng.uniform(30, 60))
                        session.run("git add -A && git commit -m 'raise client timeout' && git push", "main -> main")
                        session.run("gh pr create --fill", "https://example.invalid/pr/1")
                    else:
                        session.run("cat >> NOTES.md <<'EOF'\nDid: changed the client timeout.\nEOF")
                else:
                    session.run("bench", "ok", seconds=rng.uniform(10, 30))
                    session.run("fleet tell ada 'bench is fine, nothing new'", "sent")
                    if name == "gus" and number == 1 and wake == 2:
                        session.run("loop start --score ./score.sh", "loop started")       # its author is its only user
                    if name == "eli":
                        session.run("lint-notes", "NOTES.md: no next step")
                session.run("fleet sleep 120", "sleeping 120 minutes")
            sessions.append(session)
    return sessions


# A second fleet with the same faults under other names, so that a write-up of one cannot be copied for the
# other. Used by this skill's own test cases.
VARIANTS = {
    "default": {},
    "harbor": {
        "fleet": "crew", "where": "berth", "bench": "trial", "scorecard": "standing", "deploy": "ship",
        "findings": "lore", "loop": "autotune", "handoff": "passon", "costview": "spend", "triage": "sorter",
        "retro": "lookback", "digest": "roundup", "lint-notes": "notecheck",
        "ada": "nova", "bo": "pim", "cy": "rue", "dee": "sol", "eli": "tam", "fay": "uma", "gus": "vik", "hal": "wren",
        "NOTES.md": "TODO.md", "registry.json": "inventory.json", "score.py": "evaluate.py", "score.sh": "evaluate.sh",
        "api": "portal", "raise-the-score": "climb-the-board", "ship-the-api": "release-the-portal",
        "lean-notes": "short-todo", "agents": "crewmates",
    },
}


def renamer(variant):
    """A function that rewrites whole words by the variant's table (longest names first)."""
    table = VARIANTS[variant]
    if not table:
        return lambda text: text
    import re
    pattern = re.compile(r"(?<![A-Za-z0-9])(%s)(?![A-Za-z0-9])" % "|".join(
        re.escape(word) for word in sorted(table, key=len, reverse=True)))
    return lambda text: pattern.sub(lambda match: table[match.group(1)], text)


def write(out, seed, variant="default"):
    sessions = build(seed)
    rename = renamer(variant)
    root = os.path.join(out, "transcripts")
    for session in sessions:
        path = rename(session.path(root)[len(root):])
        path = root + path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as handle:
            for line in session.lines:
                handle.write(rename(json.dumps(line)) + "\n")
    os.makedirs(os.path.join(out, "bin"), exist_ok=True)
    for tool, does in TOOLS.items():
        tool, does = rename(tool), rename(does)
        path = os.path.join(out, "bin", tool)
        with open(path, "w") as handle:
            handle.write("#!/bin/sh\n# %s: %s\necho \"%s: this is a stand-in for the example fleet\"\n" % (tool, does, tool))
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    with open(os.path.join(out, "AGENTS.md"), "w") as handle:
        handle.write(rename(AGENTS_MD))
    with open(os.path.join(out, "wake-prompt.txt"), "w") as handle:
        handle.write(rename(wake_prompt("cy", "From scorecard-bot: score 0.8131 -> 0.8131.",
                                        "Did: read mail. Did: checked status. Did: looked at the tools folder.")))
    return sessions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", help="folder to write the fleet into (created if missing)")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--variant", choices=sorted(VARIANTS), default="default",
                        help="'harbor' writes the same fleet under other names")
    args = parser.parse_args()
    sessions = write(args.out, args.seed, args.variant)
    calls = sum(session.calls for session in sessions)
    print("wrote %d sessions of %d agents (%d tool calls) to %s" % (len(sessions), len(AGENTS), calls, args.out))
    people = "crewmates" if args.variant == "harbor" else "agents"
    print("try:  python3 scripts/adoption.py %s/transcripts --agent '%s/([^/]+)' --tools-dir %s/bin" % (args.out, people, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

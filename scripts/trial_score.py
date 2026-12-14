#!/usr/bin/env python3
"""trial_score: score a cold-start trial of something you built for agents.

A cold-start trial: give a fresh agent, with none of your context, a task that needs your tool, prompt or
doc, and read what it did. This script reads the trial's transcript and says how many calls it took to
succeed, how many attempts failed first, and how often it had to look for help.

  trial_score.py TRANSCRIPT --success 'REGEX'
        TRANSCRIPT   a Claude Code or Codex .jsonl file, or a folder (the newest transcript in it is used)
        --success    regular expression matched against each shell command, or against "tool:<name>" for
                     other tools; the first matching call that does not fail is the success
        --attempt    regular expression for calls that count as attempts at the task
                     (default: the same as --success)
  trial_score.py TRANSCRIPT --success 'mytool sync' --json

Reading the result:
  calls to first success   lower is better; 1-3 means the design was found and used at once
  failed attempts          each one is a place where the name, the flags or the error message misled
  help lookups             --help, man, README/SKILL/docs reads: fine once, a sign of guessing when repeated
  never succeeded          the agent could not find or use it: redesign before writing more instructions

Prints command shapes for each attempt, never arguments.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcripts as tr  # noqa: E402

HELP = re.compile(r"(?:^|\s)(?:--help|-h|help|man|tldr)(?:\s|$)|README|SKILL\.md|AGENTS\.md|CLAUDE\.md|/docs?/", re.I)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("transcript")
    parser.add_argument("--success", required=True)
    parser.add_argument("--attempt")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    success = re.compile(args.success)
    attempt = re.compile(args.attempt or args.success)

    files = tr.find_files([args.transcript])
    if not files:
        print("no transcript at %s" % args.transcript, file=sys.stderr)
        return 2
    file = max(files, key=lambda path: path.stat().st_mtime)
    events = list(tr.read_file(file))
    failed = {event.call_id: event.error for event in events if event.kind == "result"}
    calls = [event for event in events if event.kind == "call"]
    if not calls:
        print("no tool calls in %s" % file, file=sys.stderr)
        return 2

    def subject(event):
        return event.command or ("tool:" + event.tool + (" " + event.path if event.path else ""))

    first_success = None
    attempts, helps, errors = [], 0, 0
    for index, event in enumerate(calls, 1):
        text = subject(event)
        bad = bool(failed.get(event.call_id))
        errors += bad
        if HELP.search(text):
            helps += 1
        if attempt.search(text):
            names = tr.call_names(event)
            attempts.append((index, names[0] if names else "?", "failed" if bad else "ok"))
        if first_success is None and success.search(text) and not bad:
            first_success = index
    stamps = [event.ts for event in events if event.ts]
    usage = {}
    for event in events:
        if event.kind == "usage":
            usage[event.call_id] = max(usage.get(event.call_id, 0), sum(event.usage.values()))
    failed_before = sum(1 for index, _, state in attempts if state == "failed" and (first_success is None or index < first_success))
    result = {
        "transcript": str(file), "succeeded": first_success is not None, "calls_to_first_success": first_success,
        "failed_attempts_before_success": failed_before, "help_lookups": helps, "calls": len(calls),
        "errors": errors, "seconds": round(max(stamps) - min(stamps)) if len(stamps) > 1 else 0,
        "tokens": sum(usage.values()), "attempts": attempts,
    }
    if args.json:
        print(json.dumps(result, indent=1))
        return 0 if first_success else 1
    print(file.name)
    if first_success is None:
        print("NEVER SUCCEEDED in %d calls (%d attempts matched, %d errors, %d help lookups)" % (
            len(calls), len(attempts), errors, helps))
    else:
        print("first success at call %d of %d · %d failed attempts before it · %d help lookups · %d errors in all" % (
            first_success, len(calls), failed_before, helps, errors))
    if result["seconds"] or result["tokens"]:
        print("%d s · %d tokens through the model" % (result["seconds"], result["tokens"]))
    for index, shape, state in attempts[:20]:
        print("  call %3d  %-6s %s" % (index, state, shape))
    print("\nnext: every failed attempt names a fix. A wrong flag: accept it or say the right one in the error.\n"
          "A wrong command name: add the name the agent guessed. See references/trial.md")
    return 0 if first_success else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""adoption: which commands and tools agents actually call, and how many agents use each.

Reads Claude Code and Codex transcripts. Prints command shapes only (program and subcommand), never arguments.

  adoption.py                           every transcript under ~/.claude/projects and ~/.codex/sessions
  adoption.py PATH [PATH ...]           transcript files or folders (searched for *.jsonl)
  adoption.py --days 7                  only the last 7 days
  adoption.py --agent 'agents/([^/]+)'  name agents by a pattern over the working directory (see below)
  adoption.py --tools-dir ./bin         also say which files in ./bin were never called, or by one agent only
  adoption.py --shapes                  one row per subcommand (`git commit`) instead of per program (`git`)
  adoption.py --sub mytool              show the subcommands of your own program too (`mytool sync`); repeatable
  adoption.py --match 'evolve|lesson'   only rows matching this regular expression
  adoption.py --json                    machine-readable

An "agent" is a distinct working directory: one project on a laptop. Where each agent of a larger system owns a
directory tree, give --agent a regular expression whose first group is the agent's name, so that sessions
started anywhere inside that tree count as the same agent.
Why this matters: a tool that exists and is not called has no effect. Read this before adding another one.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcripts as tr  # noqa: E402

BACKUP = re.compile(r"(\.bak|\.orig|\.before.*|\.old|~|\.swp|\.tmp)$")


def program_of(shape: str) -> str:
    """The thing that was run: `git commit` -> git, `python3 tool.py` -> tool, `tool:Read` -> tool:Read."""
    parts = shape.split(" ")
    if parts[0] in tr.INTERPRETERS | tr.SHELLS and len(parts) > 1 and not parts[1].startswith("-"):
        return os.path.splitext(parts[1])[0]
    return parts[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", help="transcript files or folders (default: the standard locations)")
    parser.add_argument("--days", type=float, help="only the last N days")
    parser.add_argument("--agent", metavar="REGEX", help="name agents by this pattern over the working directory")
    parser.add_argument("--tools-dir", action="append", default=[], help="a folder of your own tools to check (repeatable)")
    parser.add_argument("--shapes", action="store_true", help="rows per subcommand instead of per program")
    parser.add_argument("--sub", action="append", default=[], metavar="PROGRAM",
                        help="show this program's subcommands as separate rows (repeatable; implies --shapes for it)")
    parser.add_argument("--match", help="only rows whose name matches this regular expression")
    parser.add_argument("--top", type=int, default=30, help="rows to print (default 30)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    files = tr.find_files(args.paths or tr.default_roots(), args.days)
    if not files:
        print("no transcripts found. Pass a folder, for example: adoption.py ~/.claude/projects", file=sys.stderr)
        return 2
    tr.TWO_LEVEL.update(args.sub)
    split = set(args.sub)

    calls = collections.Counter()
    sessions = collections.defaultdict(set)
    agents = collections.defaultdict(set)
    days = collections.defaultdict(set)
    all_agents, total_calls = set(), 0
    after, who = tr.since(args.days), tr.agent_namer(args.agent)
    for file in files:
        for event in tr.read_file(file, kinds=("call",), after=after):
            total_calls += 1
            agent = who(event.agent)
            all_agents.add(agent)
            day = time.strftime("%Y-%m-%d", time.gmtime(event.ts)) if event.ts else ""
            for shape in tr.call_names(event, wrappers=True):
                name = shape if args.shapes or shape.split(" ", 1)[0] in split else program_of(shape)
                calls[name] += 1
                sessions[name].add(event.session)
                agents[name].add(agent)
                days[name].add(day)

    names = [name for name in calls if not args.match or re.search(args.match, name)]
    names.sort(key=lambda name: (-len(agents[name]), -calls[name], name))
    reach = collections.Counter("1" if len(agents[n]) == 1 else "2-5" if len(agents[n]) <= 5 else
                                "6-20" if len(agents[n]) <= 20 else "over 20" for n in calls)

    tool_report = []
    for folder in args.tools_dir:
        try:
            entries = sorted(entry for entry in os.listdir(folder)
                             if os.path.isfile(os.path.join(folder, entry)) and not entry.startswith(".")
                             and not BACKUP.search(entry))
        except OSError as error:
            print("cannot read %s: %s" % (folder, error), file=sys.stderr)
            continue
        used = collections.Counter()
        by = collections.defaultdict(set)
        for shape in calls:
            program = program_of(shape)
            used[program] += calls[shape]
            by[program] |= agents[shape]
        rows = []
        for entry in entries:
            key = entry if entry in used else os.path.splitext(entry)[0]
            rows.append((entry, used.get(key, 0), len(by.get(key, ()))))
        tool_report.append((folder, rows))

    if args.json:
        print(json.dumps({
            "files": len(files), "calls": total_calls, "agents": len(all_agents),
            "commands": [{"name": n, "agents": len(agents[n]), "calls": calls[n], "sessions": len(sessions[n]),
                          "days": len(days[n])} for n in names],
            "reach": dict(reach),
            "tools_dirs": [{"dir": folder, "tools": [{"name": e, "calls": c, "agents": a} for e, c, a in rows]}
                           for folder, rows in tool_report]}, indent=1))
        return 0

    window = " · last %g days" % args.days if args.days else ""
    print("scanned %d transcript files · %d tool calls · %d agents%s" % (len(files), total_calls, len(all_agents), window))
    print("%s; names are command shapes, arguments are never shown\n" % (
        "agents are named by --agent" if args.agent else "an agent is a distinct working directory"))
    print("%7s %8s %9s %5s  %s" % ("agents", "calls", "sessions", "days", "command"))
    for name in names[:args.top]:
        print("%7d %8d %9d %5d  %s" % (len(agents[name]), calls[name], len(sessions[name]), len(days[name]), name))
    if len(names) > args.top:
        print("        ... %d more (raise --top, or filter with --match)" % (len(names) - args.top))
    print("\nreach of the %d distinct commands: one agent %d · 2-5 agents %d · 6-20 agents %d · over 20 agents %d" % (
        len(calls), reach["1"], reach["2-5"], reach["6-20"], reach["over 20"]))
    for folder, rows in tool_report:
        never = [entry for entry, count, _ in rows if not count]
        solo = [entry for entry, count, who in rows if count and who == 1]
        print("\n%s: %d tools · called %d · never called %d · called by one agent only %d" % (
            folder, len(rows), len(rows) - len(never), len(never), len(solo)))
        if never:
            print("  never called: " + " ".join(never))
        if solo:
            print("  one agent only: " + " ".join(solo))
        print("  next: for each unused tool ask what an agent is doing at the moment it would help, and whether a command\n"
              "  it already runs there could do the work or print the exact line to run. See references/commands.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())

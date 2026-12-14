#!/usr/bin/env python3
"""session_shape: what agents do once they are running.

How many runs hand something over, how many only edit files, how many only look, and how much of each
run is spent finding out where things stand before the first change.

A run is one prompt and the work that followed it: a user turn, or one wake of a scheduled agent.

  session_shape.py                        transcripts in the standard locations
  session_shape.py PATH ... --days 1      only the last day
  session_shape.py --agent 'agents/([^/]+)'    name agents by a pattern over the working directory
  session_shape.py --by-agent             also list the agents whose runs most often hand nothing over
  session_shape.py --deliver 'mytool (send|publish)' --change 'mytool set' --read 'mytool (list|show)'
                                          teach it your own commands
  session_shape.py --notes 'NEXT\\.md|MEMORY\\.md'
                                          the agent's own notes: writing there is housekeeping, not a change
  session_shape.py --sub mytool           name your program's calls with their subcommand (`mytool sync`)
  session_shape.py --json

Prints counts and command shapes only, never message text or arguments.

How a call is judged, strongest first:
  deliver   handed something over: a commit, a push, pull request or issue activity, a message, a spawned
            agent, a publish, a deploy, an HTTP request that sends data
  change    wrote, moved or deleted something that lasts, without handing it over
  read      every command in the call is a known reader
  unknown   the rest: your own scripts, build tools, an interpreter running a file, and writes that land
            only in a temporary directory or in the agent's own notes
A run is placed by its strongest call. The judgement is conservative, so the share of runs that deliver is
a lower bound until you name your own commands with --deliver, --change and --read. Each pattern is matched
against a command's first three words, or against "tool:<name>" for tools that are not a shell.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcripts as tr  # noqa: E402


def describe(run, judge):
    calls = [event for event in run if event.kind == "call"]
    effects = [tr.call_effect(event, judge) for event in calls]
    acted = [index for index, effect in enumerate(effects) if effect in ("deliver", "change")]
    stamps = [event.ts for event in run if event.ts]
    results = [event for event in run if event.kind == "result"]
    names = [name for event in calls for name in tr.call_names(event)]
    # How long each call took to come back: the time between the call and its result.
    asked = {event.call_id: event for event in calls if event.call_id and event.ts}
    waits = []
    for event in results:
        call = asked.get(event.call_id)
        if call is not None and event.ts and event.ts >= call.ts:
            found = tr.call_names(call)
            waits.append((found[0] if found else "?", event.ts - call.ts))
    return {
        "agent": run[0].agent, "session": run[0].session, "harness": run[0].harness,
        "prompt_chars": run[0].size,
        "calls": len(calls), "delivers": effects.count("deliver"), "changes": effects.count("change"),
        "reads": effects.count("read"), "unknown": effects.count("unknown"),
        "before_first_act": acted[0] if acted else len(effects),
        "seconds": (max(stamps) - min(stamps)) if len(stamps) > 1 else 0.0,
        "errors": sum(1 for event in results if event.error), "results": len(results),
        "opening": names[:3], "names": names, "waits": waits,
    }


def repeats(per_agent):
    """Whether calls told the agent anything new.

    same, total: per command, the calls that returned exactly what the same agent got from the same command
    line the time before, and all calls that came back with a result. A call that chains several commands is
    named by all of them, since any one of them may be what changed the output.
    unseen, wrote: per file name, the writes that the agent's next `cat` of that file did not show (it printed
    what it had printed before the write), and all writes.
    """
    same, total = collections.Counter(), collections.Counter()
    unseen, wrote = collections.Counter(), collections.Counter()
    for events in per_agent.values():
        events.sort(key=lambda event: event.ts or 0)
        results = {event.call_id: event for event in events if event.kind == "result" and event.call_id}
        last, read_before, pending = {}, {}, collections.Counter()
        for call in events:
            if call.kind != "call":
                continue
            for name in tr.written_files(call):
                wrote[name] += 1
                pending[name] += 1
            result = results.get(call.call_id)
            if result is None or result.error:
                continue
            digest = result.digest or "nothing"          # printing nothing every time is the same answer too
            what = call.command.strip() or (call.tool + " " + call.path).strip()
            names = tr.call_names(call)
            if what and names and call.tool.rsplit(".", 1)[-1] not in tr.FILE_WRITE_TOOLS:   # "file updated" says nothing
                label = " ; ".join(names[:3]) + (" ..." if len(names) > 3 else "")
                total[label] += 1
                if last.get(what) == digest:
                    same[label] += 1
                last[what] = digest
            name = tr.whole_file_read(call)
            if name:
                if pending[name] and read_before.get(name) == digest:
                    unseen[name] += pending[name]
                read_before[name] = digest
                pending[name] = 0
    return same, total, unseen, wrote


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--days", type=float, help="only the last N days")
    parser.add_argument("--agent", metavar="REGEX", help="name agents by this pattern over the working directory")
    parser.add_argument("--by-agent", action="store_true", help="list agents by share of runs that hand nothing over")
    parser.add_argument("--deliver", metavar="REGEX", help="your own commands that hand something over")
    parser.add_argument("--change", metavar="REGEX", help="your own commands that change something")
    parser.add_argument("--read", metavar="REGEX", help="your own commands that only read")
    parser.add_argument("--notes", metavar="REGEX", help="paths of the agent's own notes (writes there do not count)")
    parser.add_argument("--sub", action="append", default=[], metavar="PROGRAM",
                        help="name this program's calls with their subcommand (`mytool sync`); repeatable")
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    files = tr.find_files(args.paths or tr.default_roots(), args.days)
    if not files:
        print("no transcripts found. Pass a folder, for example: session_shape.py ~/.claude/projects", file=sys.stderr)
        return 2
    judge = tr.Judge(args.deliver, args.change, args.read, args.notes)
    tr.TWO_LEVEL.update(args.sub)
    after, who = tr.since(args.days), tr.agent_namer(args.agent)
    rows, per_agent = [], collections.defaultdict(list)
    for file in files:
        events = list(tr.read_file(file, after=after))
        for event in events:
            if event.kind in ("call", "result"):
                per_agent[who(event.agent)].append(event)
        for run in tr.runs(events):
            if run[0].kind == "prompt":
                row = describe(run, judge)
                row["agent"] = who(row["agent"])
                rows.append(row)
    if not rows:
        print("no runs found in %d files" % len(files), file=sys.stderr)
        return 2

    working = [row for row in rows if row["calls"]]
    delivered = [row for row in working if row["delivers"]]
    edited = [row for row in working if not row["delivers"] and row["changes"]]
    looked = [row for row in working if not row["delivers"] and not row["changes"]]
    only_read = [row for row in looked if not row["unknown"]]
    acted = delivered + edited
    total_calls = sum(row["calls"] for row in working) or 1
    orientation = sum(row["before_first_act"] for row in working)
    results = sum(row["results"] for row in rows) or 1
    errors = sum(row["errors"] for row in rows)
    openings = collections.Counter(" → ".join(row["opening"]) for row in working if row["opening"])
    repeated, in_runs = collections.Counter(), collections.Counter()
    for row in working:
        repeated.update(row["names"])
        in_runs.update(set(row["names"]))

    def calls_of(group):
        return sum(row["calls"] for row in group)

    waits = [wait for row in working for wait in row["waits"]]
    waited = collections.defaultdict(lambda: [0.0, 0])
    for name, seconds in waits:
        waited[name][0] += seconds
        waited[name][1] += 1
    wait_total = sum(seconds for _, seconds in waits)
    run_total = sum(row["seconds"] for row in working) or 1.0
    same, compared, unseen, wrote = repeats(per_agent)
    same_rows = [(name, count, compared[name]) for name, count in same.most_common() if count >= 3]
    unseen_rows = [(name, count, wrote[name]) for name, count in unseen.most_common()
                   if count >= 3 and 2 * count >= wrote[name]]

    summary = {
        "files": len(files), "runs": len(rows), "runs_with_calls": len(working),
        "agents": len({row["agent"] for row in rows}),
        "delivered": len(delivered), "only_edited": len(edited), "only_looked": len(looked), "only_read": len(only_read),
        "no_tool_call": len(rows) - len(working),
        "median_calls": {"delivered": tr.median([row["calls"] for row in delivered]),
                         "only_edited": tr.median([row["calls"] for row in edited]),
                         "only_looked": tr.median([row["calls"] for row in looked])},
        "share_of_calls": {"delivered": calls_of(delivered) / total_calls, "only_edited": calls_of(edited) / total_calls,
                           "only_looked": calls_of(looked) / total_calls},
        "median_calls_before_first_change": tr.median([row["before_first_act"] for row in acted]),
        "p90_calls_before_first_change": tr.percentile([row["before_first_act"] for row in acted], 0.9),
        "orientation_share_of_calls": orientation / total_calls,
        "error_share_of_results": errors / results,
        "median_prompt_chars": tr.median([row["prompt_chars"] for row in rows]),
        "median_seconds": tr.median([row["seconds"] for row in working]),
        "timed_calls": len(waits), "median_call_seconds": tr.median([seconds for _, seconds in waits]),
        "p90_call_seconds": tr.percentile([seconds for _, seconds in waits], 0.9),
        "share_of_run_time_waiting_on_tools": wait_total / run_total,
        "same_answer_share_of_calls": sum(same.values()) / (sum(compared.values()) or 1),
    }
    if args.json:
        summary["openings"] = openings.most_common(args.top)
        summary["repeated"] = [(name, count, in_runs[name]) for name, count in repeated.most_common(args.top)]
        summary["slowest"] = [(name, round(seconds), count) for name, (seconds, count) in
                              sorted(waited.items(), key=lambda item: -item[1][0])[:args.top]]
        summary["same_answer"] = same_rows[:args.top]
        summary["writes_the_next_read_did_not_show"] = unseen_rows[:args.top]
        print(json.dumps(summary, indent=1))
        return 0

    def pct(part, whole):
        return "%d%%" % round(100 * part / whole) if whole else "0%"

    window = " · last %g days" % args.days if args.days else ""
    print("%d runs in %d transcript files · %d agents%s" % (len(rows), len(files), summary["agents"], window))
    print("a run is one prompt and the work that followed\n")
    print("%-36s %7s %6s  %12s  %s" % ("", "runs", "", "median calls", "share of all calls"))
    for label, group in (("handed something over", delivered), ("only edited files", edited), ("only looked", looked)):
        print("%-36s %7d %6s  %12d  %s" % (label, len(group), "(" + pct(len(group), len(working)) + ")",
                                           tr.median([row["calls"] for row in group]), pct(calls_of(group), total_calls)))
    print("%-36s %7d" % ("  of those, used known readers only", len(only_read)))
    print("%-36s %7d" % ("made no tool call (left out above)", len(rows) - len(working)))
    taught = [flag for flag in ("deliver", "change", "read", "notes") if getattr(args, flag)]
    print("\nhanded over = commit, push, pull request or issue activity, a message, a spawned agent, publish, deploy,")
    print("an HTTP send%s. Scratch files%s do not count as edits." % (
        "; plus your --" + " --".join(taught) if taught else "; your own commands are unknown until you pass --deliver",
        " and the agent's notes" if args.notes else ""))
    print("\ncalls before the first edit or handover, in runs that had one: median %d · 9 in 10 runs under %d" % (
        summary["median_calls_before_first_change"], summary["p90_calls_before_first_change"] + 1))
    print("calls spent before any edit or handover, as a share of all calls: %s (a run with neither counts in full)" % pct(
        orientation, total_calls))
    print("tool calls that came back as an error: %s%s" % (pct(errors, results), (
        " (a lower bound: Codex records a failure only when the exit status is printed)"
        if any(row["harness"] == "codex" for row in rows) else "")))
    print("median prompt that starts a run: %d characters · median run: %d s" % (
        summary["median_prompt_chars"], summary["median_seconds"]))
    print("\nhow runs open (first three commands, most common):")
    for opening, count in openings.most_common(args.top // 2):
        print("  %5d  %s" % (count, opening))
    print("\nmost repeated commands (calls · share of runs that use it):")
    for name, count in repeated.most_common(args.top):
        print("  %6d · %4s  %s" % (count, pct(in_runs[name], len(working)), name))
    if waits:
        print("\ntime: a call comes back in %.1f s at the median, 9 in 10 under %.0f s · waiting on tools is %s of run time" % (
            summary["median_call_seconds"], summary["p90_call_seconds"], pct(wait_total, run_total)))
        print("where the waiting goes (total seconds · calls · seconds per call):")
        for name, (seconds, count) in sorted(waited.items(), key=lambda item: -item[1][0])[:args.top // 2]:
            print("  %8d · %6d · %6.1f  %s" % (seconds, count, seconds / count, name))
    if same_rows:
        print("\nthe same answer again: calls that returned exactly what the same agent got from the same command line")
        print("the time before · %s of all calls that returned something" % pct(sum(same.values()), sum(compared.values())))
        for name, count, of in same_rows[:args.top]:
            print("  %6d of %6d  %s" % (count, of, name))
    if unseen_rows:
        print("\nwrites the next read did not show: the file was written, then `cat` printed what it printed before")
        for name, count, of in unseen_rows[:args.top // 2]:
            print("  %6d of %6d writes  %s" % (count, of, name))
        print("  check this first: the agent's work may not be landing where it reads")
    if args.by_agent:
        per = collections.defaultdict(lambda: [0, 0])
        for row in working:
            per[row["agent"]][0] += 1
            per[row["agent"]][1] += 0 if row["delivers"] else 1
        print("\nagents by share of runs that handed nothing over (at least 5 runs):")
        ranked = sorted(((quiet / runs, runs, agent) for agent, (runs, quiet) in per.items() if runs >= 5), reverse=True)
        for share, runs, agent in ranked[:args.top]:
            print("  %4s of %4d runs  %s" % (pct(share, 1), runs, tr.short(agent)))
    print("\nnext: commands that most runs repeat before doing anything are candidates to be handed to the agent,\n"
          "in the prompt that starts the run or as the default output of one command. A command that gives the same\n"
          "answer every time is paid for and tells the agent nothing. Then read two whole transcripts yourself: the\n"
          "counts say what repeats, the transcripts say why. See references/measuring.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())

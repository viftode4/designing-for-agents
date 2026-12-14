#!/usr/bin/env python3
"""context_cost: where an agent's tokens go. Requests times context, the fixed part every request
re-reads, and the tool results that are carried longest.

An agent pays for its whole context again on every request. So a line that is always loaded costs
(its tokens x every request), and a large tool result costs (its tokens x every request after it).

  context_cost.py                      transcripts in the standard locations
  context_cost.py PATH ... --days 1
  context_cost.py --who                also list the agents that spend most
  context_cost.py --weights 0.1 1.25 1 5     cost of cache read, cache write, new input, output (per token)
  context_cost.py --json

The weights are relative prices, not money: set them from your provider's current price list.
Prints counts and command shapes only.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcripts as tr  # noqa: E402

CHARS_PER_TOKEN = 4.0   # a rough rule for English text and code; good enough to rank what is carried


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--days", type=float, help="only the last N days")
    parser.add_argument("--agent", metavar="REGEX", help="name agents by this pattern over the working directory")
    parser.add_argument("--weights", type=float, nargs=4, default=[0.1, 1.25, 1.0, 5.0],
                        metavar=("READ", "WRITE", "INPUT", "OUTPUT"))
    parser.add_argument("--who", action="store_true")
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    w_read, w_write, w_input, w_output = args.weights

    files = tr.find_files(args.paths or tr.default_roots(), args.days)
    if not files:
        print("no transcripts found. Pass a folder, for example: context_cost.py ~/.claude/projects", file=sys.stderr)
        return 2

    totals = collections.Counter()
    floors, per_agent = [], collections.Counter()
    carried = collections.defaultdict(lambda: [0.0, 0, []])     # shape -> [tokens carried, results, sizes]
    sessions = 0
    after, who = tr.since(args.days), tr.agent_namer(args.agent)
    for file in files:
        events = list(tr.read_file(file, kinds=("usage", "call", "result"), after=after))
        # One API response can be written as several lines with the same id: keep the largest reading of each.
        requests, order = {}, []
        for index, event in enumerate(events):
            if event.kind != "usage":
                continue
            if event.call_id not in requests:
                requests[event.call_id] = [index, dict(event.usage), event.agent]
                order.append(event.call_id)
            else:
                known = requests[event.call_id][1]
                for key, value in event.usage.items():
                    known[key] = max(known.get(key, 0), value)
        if not order:
            continue
        sessions += 1
        contexts, positions = [], []
        for call_id in order:
            index, usage, agent = requests[call_id]
            context = usage["input"] + usage["cache_read"] + usage["cache_write"]
            contexts.append(context)
            positions.append(index)
            for key in ("input", "cache_read", "cache_write", "output"):
                totals[key] += usage[key]
            totals["requests"] += 1
            per_agent[who(agent)] += (usage["cache_read"] * w_read + usage["cache_write"] * w_write
                                 + usage["input"] * w_input + usage["output"] * w_output)
        floors.append(min(context for context in contexts if context > 0) if any(contexts) else 0)
        # A drop of more than 40% between two requests means the context was compacted or restarted.
        resets = [positions[i] for i in range(1, len(contexts)) if contexts[i] < 0.6 * contexts[i - 1]]
        names = {}
        for event in events:
            if event.kind == "call":
                found = tr.call_names(event)
                names[event.call_id] = " + ".join(found[:2]) if found else "?"
        for index, event in enumerate(events):
            if event.kind != "result" or not event.size:
                continue
            end = next((reset for reset in resets if reset > index), len(events))
            later = sum(1 for position in positions if index < position < end)
            shape = names.get(event.call_id, "?")
            tokens = event.size / CHARS_PER_TOKEN
            carried[shape][0] += tokens * later
            carried[shape][1] += 1
            carried[shape][2].append(tokens)

    if not totals["requests"]:
        print("no usage records in %d files (the transcripts hold no token counts)" % len(files), file=sys.stderr)
        return 2
    read_all = totals["input"] + totals["cache_read"] + totals["cache_write"]
    cost = {"re-read from cache": totals["cache_read"] * w_read, "written to cache": totals["cache_write"] * w_write,
            "new input": totals["input"] * w_input, "output": totals["output"] * w_output}
    whole = sum(cost.values()) or 1
    floor = tr.median([value for value in floors if value])
    floor_share = floor * totals["requests"] / read_all if read_all else 0
    ranked = sorted(carried.items(), key=lambda item: -item[1][0])[:args.top]

    if args.json:
        print(json.dumps({
            "files": len(files), "sessions": sessions, **{key: totals[key] for key in totals},
            "average_context_per_request": read_all / totals["requests"],
            "cost_shares": {key: value / whole for key, value in cost.items()},
            "median_smallest_request": floor, "fixed_part_share_of_all_read": floor_share,
            "carried": [{"command": shape, "tokens_carried": round(data[0]), "results": data[1],
                         "median_result_tokens": round(tr.median(data[2])), "largest_result_tokens": round(max(data[2]))}
                        for shape, data in ranked]}, indent=1))
        return 0

    def big(value):
        return "%.1fB" % (value / 1e9) if value >= 1e9 else "%.1fM" % (value / 1e6) if value >= 1e6 else \
            "%.1fk" % (value / 1e3) if value >= 1e3 else "%d" % value

    window = " · last %g days" % args.days if args.days else ""
    print("%d requests in %d sessions%s" % (totals["requests"], sessions, window))
    print("tokens: re-read from cache %s · written to cache %s · new input %s · output %s" % (
        big(totals["cache_read"]), big(totals["cache_write"]), big(totals["input"]), big(totals["output"])))
    print("average context per request: %s tokens · requests per session: %d" % (
        big(read_all / totals["requests"]), round(totals["requests"] / sessions)))
    print("share of cost at weights read %g, write %g, input %g, output %g: " % tuple(args.weights)
          + " · ".join("%s %d%%" % (key, round(100 * value / whole)) for key, value in cost.items()))
    print("\nthe fixed part: the smallest request in a session is %s tokens at the median." % big(floor))
    print("every request re-reads at least that much, which is about %d%% of everything read." % round(100 * floor_share))
    print("each 1,000 tokens added to always-loaded text costs about %s tokens over this window." % big(1000 * totals["requests"]))
    print("\nwhat is carried longest (a result's tokens x the requests that re-read it):")
    print("%10s %8s %8s %8s  %s" % ("carried", "results", "median", "largest", "command"))
    for shape, (tokens, count, sizes) in ranked:
        print("%10s %8d %8s %8s  %s" % (big(tokens), count, big(tr.median(sizes)), big(max(sizes)), shape))
    if args.who:
        print("\nwho spends most (share of weighted cost):")
        for agent, value in per_agent.most_common(args.top):
            print("  %4.1f%%  %s" % (100 * value / whole, tr.short(agent)))
    print("\nnext: cut what is carried at its source (a narrower command, a count before a listing, a head with a limit),\n"
          "and move always-loaded text that most runs never use behind a command. See references/measuring.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())

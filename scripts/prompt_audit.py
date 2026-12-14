#!/usr/bin/env python3
"""prompt_audit: is the text an agent starts from a brief, or a notice board?

Two modes.

  prompt_audit.py FILE [FILE ...]            audit prompt or instruction files (a system prompt, AGENTS.md,
                                             CLAUDE.md, a task brief): size, how many things it asks for,
                                             where the first runnable command sits, and signs that it grew
                                             by patching (a later line that takes back an earlier one)
  prompt_audit.py --transcripts [PATH ...]   audit the prompts agents really received: their size, and how
                                             much of each one had already been sent earlier in the same session
        --days N       only the last N days
        --show N       print the N lines that were re-sent most (default 8; these are lines of your own prompts)
        --min-chars N  ignore prompts shorter than this (default 400: skips short chat turns)
  prompt_audit.py --json ...

Why: every always-loaded token is paid on every request, and each extra ask lowers the chance that any
one of them is acted on. Text that grows by adding a paragraph per complaint ends up contradicting itself.
The counts are simple pattern counts. Use them to compare versions of the same prompt, not as a grade.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import transcripts as tr  # noqa: E402

VERBS = {"use", "run", "read", "check", "ask", "choose", "keep", "make", "write", "send", "do", "never", "always",
         "ensure", "avoid", "prefer", "name", "add", "update", "protect", "start", "stop", "look", "see", "try", "tell",
         "report", "verify", "treat", "follow", "call", "set", "put", "leave", "take", "give", "find", "fetch", "record",
         "save", "load", "apply", "resolve", "mention", "include", "return", "respond", "answer", "consider", "remember",
         "note", "be", "think", "decide", "pick", "state", "say", "explain", "list", "create", "build", "fix", "test",
         "commit", "push", "search", "open", "close", "replace", "remove", "delete", "wait", "retry", "continue", "go"}
MODAL = re.compile(r"\b(must|should|need to|needs to|have to|has to|do not|don't|never|always|make sure|be sure|"
                   r"it is important|important:|required|you can|you may|feel free)\b", re.I)
PATCH = re.compile(r"\b(?:disregard\b|ignore (?:the|that|this|any|all)?\s*(?:above|earlier|previous|prior)\b|no longer\b|"
                   r"instead of the (?:earlier|above|previous)\b|supersedes?\b|overrides?\b|correction:|updated?\b[^.\n]{0,12}:|"
                   r"(?:as of|since) \d|earlier .{0,40} (?:is|was) wrong\b|not anymore\b|deprecated\b|was replaced by\b)", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
COMMAND = re.compile(r"`([^`\n]{2,120})`")
# A command shown outside backticks: after a `$ `, or alone on an indented line.
SHOWN = re.compile(r"^(?:\$ |\s{2,})((?:\./|/|~/)?[a-z][\w.+-]*(?: [^\n]{0,110})?)$", re.M)
POINTER = re.compile(r"(?:(?:~|\.{1,2})?/[\w.\-/]+\.\w{1,6}|\bhttps?://\S+)")


def asks(text: str) -> int:
    count = 0
    for sentence in SENTENCE.split(text):
        words = re.findall(r"[A-Za-z']+", sentence.lstrip("-*•0123456789.) \t"))
        if not words:
            continue
        if words[0].lower() in VERBS or MODAL.search(sentence):
            count += 1
    return count


def audit_text(text: str) -> dict:
    commands = [(match.start(), match.group(1)) for match in COMMAND.finditer(text)]
    commands += [(match.start(1), match.group(1)) for match in SHOWN.finditer(text) if not match.group(1).endswith((".", ":"))]
    commands.sort()
    runnable = [(at, body) for at, body in commands if re.match(r"[\w./~-]+(\s|$)", body) and " " in body or body.startswith(("./", "/"))]
    patches = []
    for number, line in enumerate(text.splitlines(), 1):
        if PATCH.search(line):
            patches.append((number, line.strip()[:110]))
    return {
        "chars": len(text), "tokens_estimate": round(len(text) / 4), "lines": text.count("\n") + 1,
        "asks": asks(text), "commands": len(commands), "pointers": len(POINTER.findall(text)),
        "first_command_at": round(100 * runnable[0][0] / max(1, len(text))) if runnable else None,
        "patch_lines": patches,
    }


def audit_files(paths, as_json):
    out = []
    for path in paths:
        try:
            text = open(path, errors="replace").read()
        except OSError as error:
            print("cannot read %s: %s" % (path, error), file=sys.stderr)
            continue
        out.append((path, audit_text(text)))
    if as_json:
        print(json.dumps([{"file": path, **result} for path, result in out], indent=1))
        return 0 if out else 2
    for path, result in out:
        print("%s" % path)
        print("  %d characters · about %d tokens · %d lines" % (result["chars"], result["tokens_estimate"], result["lines"]))
        print("  asks for about %d things · names %d commands · points to %d files or links" % (
            result["asks"], result["commands"], result["pointers"]))
        if result["first_command_at"] is None:
            print("  no runnable command is shown (in backticks, after a $, or on an indented line): the reader has to\n"
                  "  work out how to act")
        else:
            print("  the first runnable command sits %d%% of the way in" % result["first_command_at"])
        if result["patch_lines"]:
            print("  %d lines take back or override earlier text (signs of growth by patching):" % len(result["patch_lines"]))
            for number, line in result["patch_lines"][:6]:
                print("    line %d: %s" % (number, line))
        print("  if always loaded: every request re-reads these ~%d tokens (see context_cost.py for the request count)\n" % (
            result["tokens_estimate"]))
    print("next: state the one outcome first, then the check that shows it is done, then the means with exact commands.\n"
          "Move standing background behind a command. See references/prompts.md")
    return 0 if out else 2


def audit_transcripts(paths, days, show, min_chars, as_json):
    files = tr.find_files(paths or tr.default_roots(), days)
    if not files:
        print("no transcripts found. Pass a folder, for example: prompt_audit.py --transcripts ~/.claude/projects", file=sys.stderr)
        return 2
    sizes, ratios, ask_counts, preambles = [], [], [], []
    resent_lines = collections.Counter()
    resent_times = collections.Counter()
    total_chars = total_resent = 0
    after = tr.since(days)
    for file in files:
        seen = set()
        first = True
        preamble = 0
        for event in tr.read_file(file, kinds=("prompt", "context"), after=after):
            if event.kind == "context":
                if first:
                    preamble += event.size      # instruction files and notes the harness sends before the first prompt
                continue
            if event.size < min_chars:
                continue
            lines = [line.strip() for line in event.text.splitlines() if len(line.strip()) >= 20]
            repeated = [line for line in lines if line in seen]
            body = sum(len(line) for line in lines) or 1
            again = sum(len(line) for line in repeated)
            sizes.append(event.size)
            ask_counts.append(asks(event.text))
            total_chars += event.size
            if not first:
                ratios.append(again / body)
                total_resent += again
                for line in repeated:
                    resent_lines[line] += len(line)
                    resent_times[line] += 1
            seen.update(lines)
            if first and preamble:
                preambles.append(preamble)
            first = False
    if not sizes:
        print("no prompts of %d characters or more in %d files" % (min_chars, len(files)), file=sys.stderr)
        return 2
    summary = {
        "files": len(files), "prompts": len(sizes), "median_chars": tr.median(sizes), "p90_chars": tr.percentile(sizes, 0.9),
        "median_asks": tr.median(ask_counts), "later_prompts": len(ratios),
        "median_share_already_sent": tr.median(ratios) if ratios else 0.0,
        "chars_sent": total_chars, "chars_resent": total_resent,
        "sessions_with_recorded_preamble": len(preambles), "median_preamble_chars": tr.median(preambles),
    }
    if as_json:
        summary["most_resent"] = [{"line": line[:120], "times": resent_times[line], "chars": chars}
                                  for line, chars in resent_lines.most_common(show)]
        print(json.dumps(summary, indent=1))
        return 0
    window = " · last %g days" % days if days else ""
    print("%d prompts of %d characters or more in %d transcript files%s" % (len(sizes), min_chars, len(files), window))
    print("size: median %d characters (about %d tokens) · 9 in 10 under %d" % (
        summary["median_chars"], summary["median_chars"] / 4, summary["p90_chars"]))
    print("each prompt asks for about %d things at the median" % summary["median_asks"])
    if preambles:
        print("before the first prompt, %d sessions were also sent instruction text: median %d characters (about %d tokens)" % (
            len(preambles), summary["median_preamble_chars"], summary["median_preamble_chars"] / 4))
    if ratios:
        print("of a later prompt in a session, %d%% at the median had already been sent word for word earlier in it" % round(
            100 * summary["median_share_already_sent"]))
        print("re-sent text: %d of %d characters (%d%%)" % (total_resent, total_chars, round(100 * total_resent / max(1, total_chars))))
        if show:
            print("\nlines re-sent most (times · characters in total):")
            for line, chars in resent_lines.most_common(show):
                print("  %5d · %8d  %s" % (resent_times[line], chars, line[:96] + ("…" if len(line) > 96 else "")))
    print("\nnext: send standing text once per session and a one-line pointer after that; put what caused this run first.\n"
          "See references/prompts.md")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--transcripts", action="store_true", help="treat paths as transcript folders")
    parser.add_argument("--days", type=float)
    parser.add_argument("--show", type=int, default=8)
    parser.add_argument("--min-chars", type=int, default=400)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.transcripts:
        return audit_transcripts(args.paths, args.days, args.show, args.min_chars, args.json)
    if not args.paths:
        parser.print_usage(sys.stderr)
        print("give prompt files to audit, or --transcripts to audit the prompts agents received", file=sys.stderr)
        return 2
    return audit_files(args.paths, args.json)


if __name__ == "__main__":
    sys.exit(main())

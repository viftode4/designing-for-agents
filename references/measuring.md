# Measuring: what the scripts print and how to read it

The scripts read the transcripts that Claude Code and Codex already write. They need Python 3.9 or later and nothing else. They print counts and command shapes (`git commit`, `mytool`), never arguments and never message text. The one exception is `prompt_audit.py --transcripts --show N`, which prints lines of the prompts your own system sent.

The examples below are real output on the made-up fleet that ships with this skill. To follow along:

```bash
python3 examples/make_fleet.py /tmp/fleet
```

## Contents

1. Before you run anything
2. `adoption.py`: what gets used
3. `session_shape.py`: what a run amounts to
4. `context_cost.py`: where the tokens go
5. `prompt_audit.py`: what the agent starts from
6. From a reading to a change
7. Telling whether a change helped
8. What these numbers cannot tell you

## 1. Before you run anything

With no path, the scripts read `~/.claude/projects` and `~/.codex/sessions`. If `CLAUDE_CONFIG_DIR` or `CODEX_HOME` is set, they read only the one that is set, so that a machine with more than one profile does not have the other profile read by accident. Pass folders or files to choose exactly what is read.

`--days N` keeps events from the last N days. A week of transcripts for a couple of hundred agents is tens of gigabytes and takes a few minutes.

By default an agent is a working directory: one project on a laptop. Where each agent of a larger system owns a directory tree, sessions started in its subdirectories would count as separate agents. Give `--agent` a regular expression whose first group is the name:

```bash
python3 scripts/adoption.py /tmp/fleet/transcripts --agent 'agents/([^/]+)'
```

A run is one prompt and the work that followed: a user turn in an interactive session, or one wake or one delivered message for a scheduled agent. Instruction files, compaction summaries and local command output are context. They do not start a run.

The scripts know common programs. They do not know yours. Three options teach them, and each takes a regular expression matched against the first three words of a command (or against `tool:<name>` for tools that are not a shell):

| Option | Meaning | Example |
|---|---|---|
| `--deliver` | hands something to someone else | `'^fleet tell\|^mytool publish'` |
| `--change` | changes something lasting | `'^mytool set'` |
| `--read` | only reads | `'^fleet (who\|inbox)'` |
| `--notes` | paths of the agent's own notes; writing there is housekeeping | `'NOTES\.md$'` |
| `--sub NAME` | show this program's subcommands as separate names | `--sub fleet` |

## 2. `adoption.py`: what gets used

```bash
python3 scripts/adoption.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' --tools-dir /tmp/fleet/bin
```

```
scanned 16 transcript files · 1308 tool calls · 8 agents

 agents    calls  sessions  days  command
      8      393        16     2  cat
      8      360        16     2  fleet
      8      190        16     2  git
      8      115        16     2  tail
      8       47        16     2  scorecard
      3      178         6     2  score
      3       48         6     2  deploy
      3       28         6     2  where
        ... 9 more (raise --top, or filter with --match)

reach of the 17 distinct commands: one agent 3 · 2-5 agents 9 · 6-20 agents 5 · over 20 agents 0

/tmp/fleet/bin: 13 tools · called 8 · never called 5 · called by one agent only 3
  never called: costview digest handoff retro triage
  one agent only: findings lint-notes loop
```

How to read it:

- The top rows are the agents' habits, and they are the interface you can build on. A capability reached through one of these commands needs no teaching.
- Look at where your own tools sit. A tool called by most agents is part of the working path. A tool called by one agent is its author's. A tool never called has no effect, however good it is.
- "Called" means an agent ran the tool as a command. Reading a tool's source does not count. A tool that only a timer or a hook runs will show as never called, which is correct for this question: no agent reaches for it.
- A name like `score` comes from `python3 score.py`: a script agents run through an interpreter. Many such names, each used by one agent, are helpers agents wrote for themselves. A cluster of similar ones means the same helper is being rewritten, and a shared tool would be used if it were found.
- `--sub NAME` splits your own CLI into its verbs:

```
 agents    calls  sessions  days  command
      8      115        16     2  fleet inbox
      8      115        16     2  fleet sleep
      8      115        16     2  fleet who
      2       15         4     2  fleet tell
```

For each unused tool ask, in order: at what moment would it help, what is the agent running at that moment, and can that command do the work or print the line that does? Here `loop` runs a scored search unattended, and three agents run `python3 score.py` 178 times by hand. The moment is the third hand-scored candidate, and the place is the scorer's output. If there is no such moment, the tool has no user.

## 3. `session_shape.py`: what a run amounts to

```bash
python3 scripts/session_shape.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' --by-agent \
  --sub fleet --deliver '^fleet tell' --read '^fleet (who|inbox|sleep)' --notes 'NOTES\.md$'
```

```
115 runs in 16 transcript files · 8 agents

                                        runs         median calls  share of all calls
handed something over                     40  (35%)            13  39%
only edited files                         28  (24%)            18  36%
only looked                               47  (41%)             7  25%
made no tool call (left out above)         0

calls before the first edit or handover, in runs that had one: median 5 · 9 in 10 runs under 7
calls spent before any edit or handover, as a share of all calls: 52% (a run with neither counts in full)
tool calls that came back as an error: 1%
median prompt that starts a run: 2575 characters · median run: 74 s

how runs open (first three commands, most common):
    115  fleet who → fleet inbox → tail

most repeated commands (calls · share of runs that use it):
     393 · 100%  cat
     178 ·  24%  python3 score.py
     115 · 100%  fleet who
     115 · 100%  git status

time: a call comes back in 1.6 s at the median, 9 in 10 under 37 s · waiting on tools is 61% of run time
where the waiting goes (total seconds · calls · seconds per call):
      7969 ·    178 ·   44.8  python3 score.py
       728 ·     48 ·   15.2  deploy

the same answer again: calls that returned exactly what the same agent got from the same command line
the time before · 76% of all calls that returned something
     339 of    393  cat
     107 of    115  fleet who
     107 of    115  fleet inbox ; tail
     107 of    115  git status

writes the next read did not show: the file was written, then `cat` printed what it printed before
      78 of     84 writes  NOTES.md
  check this first: the agent's work may not be landing where it reads
```

Each run is placed by its strongest call:

- A run that handed something over made a commit, a push, pull request or issue activity, a message, a spawned agent, a publish, a deploy, or an HTTP request that sends data.
- A run that only edited files made lasting writes and handed nothing over. It is work in progress, or work that never left the agent's directory.
- A run that only looked read things, ran things whose effect is unknown, or wrote scratch files and its own notes.

The judgement is conservative. Your own commands are "unknown" until you name them, so the first reading of a system with home-made tools understates what was handed over. Name them and read it again. Also decide what handing over means for you. In a fleet where agents mostly message each other, counting a message as a handover makes every run look productive. Read it both ways: once with messages, once with only what leaves the fleet.

How to read it:

- A large "only looked" share with few calls each means runs are being started for events that need no work. Look at what starts them (`loops.md`, "Whether to start a run").
- A large "only edited" share, in a system that is supposed to ship, means work is piling up locally. Look for the missing last step: a check the agent can run, an easy way to hand over.
- Here all 115 runs open with the same commands. Every run is paying to rediscover the same facts. Put those facts in the text that starts the run, or make one command print them.
- A high median of calls before the first edit means finding out where things stand is expensive. The handoff note is not doing its job.
- Time is a cost an agent cannot feel. A command that is slow and repeated (`python3 score.py`: 178 calls, 45 s each) is work that belongs in a job or a loop that runs without the agent.
- When the error share is above about 10%, find which commands fail. `trial_score.py` on one transcript shows them in order. Repeated failures of one command are a fault in that command's design.
- "The same answer again" counts calls that returned exactly what the same agent got from the same command line the time before. A command high on that list is run by habit or because a line of standing text says to, and it tells the agent nothing. The example fleet is made up and its tools print fixed text, so its 76% is far above a real system. One real fleet of about 225 agents read 4%, and the largest item was polling of commands that were still running.
- "Writes the next read did not show" lists files that were written and then printed unchanged. A file there means the agent's work is not landing where it reads: a wrong directory, a sandbox, a tool that reports success and writes nothing. Check that before anything else in the report, because every other reading depends on it.
- `--by-agent` lists the agents whose runs most often hand nothing over. It is a list of places to look. An agent blocked on a login will top it.

## 4. `context_cost.py`: where the tokens go

```bash
python3 scripts/context_cost.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' --who
```

```
1308 requests in 16 sessions
tokens: re-read from cache 52.3M · written to cache 219.3k · new input 225.4k · output 232.6k
average context per request: 40.4k tokens · requests per session: 82
share of cost at weights read 0.1, write 1.25, input 1, output 5: re-read from cache 76% · written to cache 4% · new input 3% · output 17%

the fixed part: the smallest request in a session is 20.8k tokens at the median.
every request re-reads at least that much, which is about 52% of everything read.
each 1,000 tokens added to always-loaded text costs about 1.3M tokens over this window.

what is carried longest (a result's tokens x the requests that re-read it):
   carried  results   median  largest  command
     13.4M      292       30    10.5k  cat
    266.7k      178       34       34  python3 score.py
    173.8k      245        5       36  fleet
```

How to read it:

- Re-read tokens dominate. Cost is roughly requests times average context, so there are two levers: fewer requests per result, and a smaller context per request.
- The fixed part is what a session carries before it has done anything: system prompt, tool definitions, instruction files, the first prompt. Every request pays it again. "Each 1,000 tokens added" is the price list for always-loaded text at your volume.
- "What is carried longest" ranks commands by result size times the number of later requests that re-read the result. Here one `cat` returned 10,500 tokens early in each session, and that single habit is a quarter of everything re-read. A large "largest" next to a small "median" is one bad call. A large total with small results is a command called very often.
- The weights are relative prices per token for cache reads, cache writes, new input and output. The defaults are illustrative. Set them from your provider's current price list with `--weights`.
- `--who` shows which agents spend most.

## 5. `prompt_audit.py`: what the agent starts from

```bash
python3 scripts/prompt_audit.py /tmp/fleet/AGENTS.md
python3 scripts/prompt_audit.py --transcripts /tmp/fleet/transcripts --show 3
```

```
/tmp/fleet/AGENTS.md
  1276 characters · about 319 tokens · 28 lines
  asks for about 15 things · names 0 commands · points to 1 files or links
  no runnable command is shown (in backticks, after a $, or on an indented line): the reader has to
  work out how to act
  4 lines take back or override earlier text (signs of growth by patching):
    line 14: - UPDATE 12 Feb: ignore the previous line, asking first slowed everything down. Use your judgment.
```

```
115 prompts of 400 characters or more in 16 transcript files
size: median 2575 characters (about 643 tokens) · 9 in 10 under 2579
each prompt asks for about 21 things at the median
of a later prompt in a session, 100% at the median had already been sent word for word earlier in it
re-sent text: 237702 of 295971 characters (80%)

lines re-sent most (times · characters in total):
     99 ·    10791  Remember what the owner said on 3 March: think bigger, do the boldest thing you can, do not wait…
```

How to read it:

- The number of asks is a simple pattern count: sentences that open with a verb or contain "must", "should", "never" and the like. Use it to compare two versions of one prompt. More asks means each one gets less attention.
- If no runnable command is shown, or the first one sits far down, the reader has to work out how to act.
- Lines that override earlier text are the marks of growth by patching. Fix the earlier line and delete the override.
- Text sent again in every prompt of a session is paid for again and adds nothing after the first time. Send it once per session and point to it afterwards. The "lines re-sent most" list shows where to start.

## 6. From a reading to a change

| Reading | Likely cause | Where to look |
|---|---|---|
| A tool is never called | Nothing names it, it does not show up at the moment, or it costs more than the habit | `SKILL.md`, "Where to put it"; `commands.md`, "A capability nobody found" |
| A tool is called by its author only | Others never met it, or it needs setup | same |
| Many one-off scripts with similar names | A missing or unfound shared tool | same |
| A file is written and the next read does not show it | Work is not landing where the agent reads | Paths, sandboxes and working directories, before anything else |
| A command returns the same answer every time | It is run by habit or by a line of standing text | Remove the line, or have the system say it only when it changes |
| Most runs only look | Runs are started for events that need no work | `loops.md`, "Whether to start a run" |
| Runs edit and never hand over | No runnable check, or no easy last step | `prompts.md`, "What an agent needs to work until done" |
| Every run opens with the same commands | The starting text does not say where things stand | `prompts.md`, "Order" |
| One slow command repeated by hand | Work that should run without the agent | `loops.md`, "Work that is longer than a run" |
| High error share on one command | The command's defaults or errors mislead | `commands.md`, "Errors" |
| Large fixed part | Always-loaded text and tool definitions | `prompts.md`, "Size" |
| One command dominates "carried" | Unbounded output | `commands.md`, "Output" |
| High re-sent share | Standing text repeated in every prompt | `prompts.md`, "Size" |
| Lines that override earlier lines | Growth by patching | `prompts.md`, "Growth by patching" |

## 7. Telling whether a change helped

The simple way is to make the change for everyone and read the same number for the days before and after. It is fast, and it is fooled by anything else that changed in those days.

A fleet with transcripts can also run both versions at once:

1. Split the agents by name: hash each name and take the even half as the test group. The split is stable, needs no bookkeeping, and nobody chooses who is in it.
2. Change one thing for the test group: one block of the prompt, one default, one output line.
3. Decide the reading first: the number you expect to move and the direction. Write it down.
4. Run both groups for the same period, at least a day, and long enough for a few hundred runs in each.
5. Read both groups with the same script and flags. Point the script at each group's transcripts.
6. Keep the change if the reading moved and nothing else got worse. Otherwise revert. A revert is a result.

Pitfalls:

- Two halves of a fleet doing different jobs differ before you change anything. Compare each group with its own earlier period as well.
- If the agents can see the reading, some will move it without doing what you wanted. Read a second number they cannot see.
- Anything new gets tried once. Read again a week later.
- If several things change at once, nobody knows which one worked.

## 8. What these numbers cannot tell you

- They do not say whether the work was good. A commit counts as a handover whether it is right or wrong. Pair these readings with a result from outside: tests passing, a score, a merged pull request, a person's answer.
- Effects are estimates. Shell text is parsed by rules, and your own commands are unknown until you name them. Compare like with like.
- A command that shares its name with a well-known program is judged as that program. If your own CLI is called `mail` or `deploy`, every call to it counts as a handover until you name its verbs with `--read`, `--change` and `--deliver`. Your patterns are checked before the built-in rules.
- Failures in Codex transcripts are counted only when the exit status was printed, so the error share there is a lower bound.
- Transcripts hold what was sent as messages. A harness's own system prompt and tool definitions show up only as the size of the fixed part.
- Token counts of single results are estimated at four characters per token. That is good enough for ranking and too rough for billing.

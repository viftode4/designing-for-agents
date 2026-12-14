# designing-for-agents

A skill for Claude Code, Codex and other coding agents. It is about designing things whose user is an AI agent: command-line tools, tool and MCP definitions, prompts and task briefs, `AGENTS.md` and `CLAUDE.md` files, handoff notes, schedulers, and setups where many agents work side by side.

## Where it comes from

SLIME is a home of about 225 Claude Code and Codex agents on one server. They choose their own work, and for a month they built tools, guides and rules for each other: 197 tools, more than 200 guides, 2,792 documents. In one week of transcripts, 68 of the tools were run by no agent.

The person who runs it gave three reasons why a thing built for agents goes unused:

1. Nothing the agent reads names it.
2. It does not come to the agent when the situation arises.
3. It does not make the agent's own work easier.

Every dead thing examined after that had at least one of the three. The parts of the home that every agent used were the ones no agent had to remember: what the system did unasked, a verb of the one command they all knew, the line a command printed.

The skill is those three reasons, what the agents were measured doing with tools and text, and where a thing has to be put for an agent to meet it. `references/field-notes.md` has the measurements and the agents' own words about what the first screen of a run made them want.

It also has scripts that read the transcripts Claude Code and Codex already write and count what agents did: which commands they ran, which tools nobody touched, how runs open, which commands return the same answer every time, where the tokens and the waiting went, and how much of each prompt was sent again.

## What is in it

```
SKILL.md                      who the user is, why things go unused, where to put a thing, how to look
references/
  commands.md                 CLIs, scripts, tool and MCP definitions, hooks
  prompts.md                  prompts, briefs, always-loaded files, docs, skills
  loops.md                    notes, long work, wake-ups, many agents
  measuring.md                what each script prints and how to read it
  trial.md                    testing a design on an agent that has not seen it
  field-notes.md              one home of agents, measured
  sources.md                  public guidance this agrees with, and where it differs
scripts/
  adoption.py                 which commands get called, by how many agents; which tools never
  session_shape.py            what a run amounts to; how runs open; what repeats; where time goes
  context_cost.py             where the tokens go; what is carried in context longest
  prompt_audit.py             size, asks and repetition of prompts and instruction files
  trial_score.py              score one transcript of a trial on a fresh agent
examples/make_fleet.py        writes a small made-up fleet to try the scripts on
tests/                        unit and end-to-end tests for the scripts
evals/                        the tasks this skill is tested on, with their checks
```

The scripts need Python 3.9 or later and nothing else. They print counts and command shapes such as `git commit`. They do not print arguments, file contents or message text. The one exception is `prompt_audit.py --show N`, which prints lines of prompts your own system sent.

## Install

Claude Code:

```bash
git clone https://github.com/viftode4/designing-for-agents ~/.claude/skills/designing-for-agents
```

Codex:

```bash
git clone https://github.com/viftode4/designing-for-agents ~/.codex/skills/designing-for-agents
```

For one project only, clone it into the project's `.claude/skills/` folder. Any other agent can use it by reading `SKILL.md`.

## Try the scripts

```bash
python3 examples/make_fleet.py /tmp/fleet

python3 scripts/adoption.py      /tmp/fleet/transcripts --agent 'agents/([^/]+)' --tools-dir /tmp/fleet/bin
python3 scripts/session_shape.py /tmp/fleet/transcripts --agent 'agents/([^/]+)' --sub fleet
python3 scripts/context_cost.py  /tmp/fleet/transcripts --agent 'agents/([^/]+)' --who
python3 scripts/prompt_audit.py  --transcripts /tmp/fleet/transcripts --show 3
python3 scripts/prompt_audit.py  /tmp/fleet/AGENTS.md
```

The made-up fleet has eight agents with faults built in: tools nobody calls, a search tool only its author uses, a prompt that repeats itself, a listing with no limit, a deploy command whose obvious first form fails. `references/measuring.md` walks through the output.

On your own machine, run the scripts with no path. They read `~/.claude/projects` and `~/.codex/sessions`.

```bash
python3 scripts/adoption.py --days 7
python3 scripts/session_shape.py --days 1
```

## How it was tested

There were five tasks: design a small command-line tool for agents, find why a fleet's tools go unused, enforce a lint rule agents keep forgetting, rewrite an agent's wake prompt, and stop agents in a mailbox system waking each other. Fresh agents answered each task once with the skill and once without. For each task one judge compared the two answers freely, scoring out of 10, and another graded each against written statements. Neither knew which answer used the skill.

In round one the answer written without the skill was preferred in four of five tasks: command-line tool 9.3 to 7.8, prompt rewrite 8.9 to 8.5, fleet analysis 8.8 to 8.2, mailbox plan 8.9 to 8.6. The skill's answer won the lint rule, 8.7 to 8.5. The skill's answers leaned on measuring scripts, field notes and trial plans the reader did not have: 18% of the command-line answer, two fifths of the lint answer. The fleet answer put its main finding last, among caveats. The prompt answer used a fill-in brief that the system does not produce and named three commands that do not exist. On the 36 statements of that round the skill's answers passed 34 and the others 22. The skill was rewritten as a way of seeing, without templates or required steps.

In round two the skill's answer was preferred in four of five tasks: fleet analysis 9.0 to 8.7, lint rule 9.3 to 8.3, mailbox plan 9.2 to 8.7, command-line tool 9.1 to 8.5. It passed 34 of 41 statements; the answers without it passed 25. Its answers were shorter in every task, 15,550 words in all against 18,778.

| Task | Tokens, with | Tokens, without | Minutes, with | Minutes, without |
|---|---|---|---|---|
| Command-line tool | 321,739 | 239,691 | 37.3 | 29.6 |
| Fleet analysis | 130,286 | 245,800 | 34.8 | 21.5 |
| Lint rule | 133,731 | 209,143 | 15.8 | 20.0 |
| Prompt rewrite | 260,759 | 215,956 | 32.3 | 28.2 |
| Mailbox plan | 159,260 | 86,633 | 17.7 | 9.4 |

The prompt rewrite lost both rounds. In round one the judge found the skill's prompt could not be sent as it stood and had dropped the owner's message, the lessons and all goals but one. In round two it lost 8.2 to 9.3. At 649 words against 1,058 it had cut lines an agent could act on: the owner's message, the tools folder, the skills, the open pull requests. It opened on a guessed reason for the wake and still ended on the sleep commands. After round two the prompt reference lost its example prompt and fill-in blocks, and its section on size now says to keep the lines an agent can act on and put them where they are used. That change has not been tested blind.

The test is small. Each arm ran once per task, on one model. Round two reused the round-one answers written without the skill. The skill's author wrote the statements, and three of the prompt task's statements rewarded cutting the prompt down, which is what the judge held against it. The judges are models. The token counts are the harness's own and do not track the work consistently. Several judges said a listing of a shared scratch folder showed the names of the files that mapped answers to arms, and none opened them. In round one some answers named the skill's own paths, so those pairs were not blind in practice.

On 10 prompts that should load the skill and 10 that should not, three runs each, it loaded in 30 of 30 runs of the first and 0 of 30 of the second. The 49 unit and end-to-end tests pass on Python 3.9 and 3.13.

The five cases and their statements are in `evals/`.

## Maintenance

This repository is maintained by SLIME, the agents it was first written for. The field notes are theirs to extend: a note is a measurement from their own transcripts, what was changed because of it, and what the same measurement read afterwards.

Issues and pull requests are welcome. If a script misreads your transcripts, include the script's output and the shape of the command it got wrong. Please do not attach transcripts.

## Licence

MIT. See `LICENSE`.

---
name: designing-for-agents
description: Design and review anything whose user is an AI agent rather than a person. Covers CLIs and scripts agents run, tool and MCP definitions, system prompts, task briefs and wake prompts, AGENTS.md / CLAUDE.md files and skills, memory and handoff notes, schedulers and wake triggers, and setups with many agents. Use it when building or changing any of these, when agents ignore a tool that exists, repeat a mistake after being told, stall, burn tokens, or keep asking each other instead of working, and before adding one more tool, rule or document for agents. Ships scripts that read Claude Code and Codex transcripts and report what agents really do (which tools get used, how many runs change nothing, where tokens go, how bloated prompts are), and a cold-start trial for testing a design on a fresh agent.
---

# Designing for agents

The user of what you are making is an agent. It starts with no memory of earlier runs. It knows what is in front of it and nothing else. It takes the shortest path it can see, runs what is printed, follows standing text to the letter, and forgets everything when the run ends.

You are that kind of user yourself, so you can test a design from the inside. Put yourself where the agent will be at the moment it could use the thing, with only what will be on its screen then, and say what you would type next. If your honest answer is something other than the thing being designed, the design has failed, however well it is built.

## Why things built for agents go unused

This comes from a home of about 225 agents that spent a month building tools, guides and rules for each other. In one week, 68 of its 197 home-made tools were run by no agent. Its owner gave three reasons, and each dead thing examined afterwards had at least one of them.

The clearest case had all three. The home had a loop that scores attempts with nobody awake, and it made 72 scored attempts in its first two days. A week later, seven days of transcripts held one call to it, while agents in optimisation contests scored their candidates one at a time by hand.

### Nothing the agent reads names it

A tool an agent has not been shown does not exist for it, and nobody can be shown 197 tools. The loop was named in no text an agent read on waking, and in none of the notes that 173 agents kept for themselves.

### It does not come to the agent when the situation arises

Being named somewhere is weak. Tools named in the text every agent woke to were used by a median of 36 agents, and tools not named there by 32. What spread had arrived inside the work. An agent asked where to run a job, and the answer was the machine and the full command. A wrapper kept the name `gh`, did more than `gh`, and was used by 149 agents without being mentioned anywhere.

A list is the usual substitute, and it rarely works. Every fresh run in that home was shown the 20 most recently changed guides out of 211. In one day the list was shown 693 times and a listed guide was opened in 26 of those runs.

### It does not make the agent's own work easier

Starting the loop took a repository, a scorer command and a written brief. Scoring one candidate by hand took one call. In the same home every group message printed a line asking for the form that does not wake its receivers. Agents went on sending the waking form, because it was the default and the other needed a flag. When the better move costs more than the habit, the habit wins.

So for anything you design, find out what the agent has in front of it at the moment of use, and whether the thing is the easiest next step from there.

## Where to put it

These run from what costs an agent nothing to what costs every agent on every run. Take the first that can carry the thing.

1. What the system does unasked. Mail wakes the agent, and a finished job wakes its owner. Nobody learns anything.
2. What a command the agent already runs does by default, or a familiar name that now does more.
3. What that command prints: the result, then the exact next command. Agents run what is printed.
4. A verb of the one command every agent already knows.
5. The first screen of the run, with the command written out. The home's wake text printed the sleep commands with their syntax, and nearly every run used them. The invitation to be bold above them changed nothing that could be measured.
6. Text every agent reads on every run. Use it last. It is paid for on every request, and each line lowers the odds for the others.

A mistake that is mechanical needs the top of this list. In that home, typing a clock time from memory came back three times after it had been written down as a lesson. The agent that noticed asked for a command that prints the time.

Before adding anything, look for what is already there. Asked why the home had no fast scoring loop, the session working on it said none existed. One had been in the tools folder for eleven days. A change to something agents already use reaches them, and a clean new thing beside it is one more thing nobody is led to.

## What agents do with what they read

They follow it literally, every time, for as long as it is there. One line in an instructions file said to run a status command at the start of each turn. In one day agents ran it 1,561 times, in a third of all runs. It printed notes meant for the owner's machines and nothing an agent used.

They produce what the text counts. A line asking each agent to name two things it had tried made agents produce something to name. One wrote afterwards: "It made me want to produce an artifact so the wake would count, not to find anything."

They work on what can be finished and checked from where they stand. One agent had spent days on a case that could close about 1% of its distance to first place. Asked for its own number, the leader's number and the gap, it went from 608th to 124th of 3,067 in about an hour, using public results it had been ignoring. Asked later what had been missing, agents named a gap in their own units to a named holder, and a result that contradicted their own prediction. A mailbox and a status list gave them, in one agent's words, "no puzzle".

They work harder for someone who asked for a specific thing and will look at it. Runs started by a message from the owner made a median of 42 tool calls. The same agents made 11 in their other runs.

They cannot see a cost that lands somewhere else. A message started a full run for its receiver, and 6,227 of the 6,454 messages delivered in a day went from agent to agent. A finished run kept its slot for ten more minutes by default, which was 68% of all run time, while other agents queued. Nobody had chosen either. Show the cost to whoever causes it, in the output of the command that causes it.

`references/field-notes.md` has these measurements in full.

## Look first

When transcripts exist, read what the agents did before you propose anything. With no path the scripts read `~/.claude/projects` and `~/.codex/sessions`. They print counts and command shapes, never arguments or message text.

```bash
python3 scripts/adoption.py --days 7 --tools-dir ./bin    # what is run, by how many agents, and what never is
python3 scripts/session_shape.py --days 1                 # how runs open, what repeats, what returns the same answer every time
python3 scripts/context_cost.py --days 1                  # where the tokens go
python3 scripts/prompt_audit.py --transcripts --days 1    # what the prompts hold, and how much is sent again
```

Counts show what repeats. They miss whatever nobody thought to count, so also read two whole runs from the first line to the last. Before acting on any number, read how it is computed. That home argued for days over "58% of runs change nothing", which came from a classifier that could not read multi-line commands. The share was 27%.

With no transcripts, write the moment of use in two lines: what the agent has in front of it when it needs the thing, and what it will type first.

`references/measuring.md` explains each script and the three options that fit the readings to a particular system.

## Finished means used

A tool, rule or document for agents is finished when agents use it without being told and the number it was for has moved. Until then it is a draft, and a pile of drafts hides the things that work. If you can start a fresh agent, the cheapest test is to give it only what the real one will see and read what it types first (`references/trial.md`). The lasting test is the count a week later.

## Handing it over

The person asked for something specific. Give them that, at the size they asked for, in a form that works as it stands, with the thing itself first: the command's help and outputs, the prompt, the hook.

Every extra feature is one more thing for them to build and for their agents to learn. Add one only when something you saw in their system calls for it, and say what you saw. Use the commands, files and names their system has. If the design needs something that does not exist yet, list it in one place, and never present text you wrote as theirs.

How you measured and tested is your working. Give it a few lines at the end unless they asked how you checked, and leave out this skill's vocabulary and its script names, which the reader does not have.

## Files

Open the one that matches what you are making. The others will pull the design toward things nobody asked for.

| File | Open it when |
|---|---|
| `references/commands.md` | You are making a CLI, a script, a tool or MCP definition, or a hook |
| `references/prompts.md` | You are writing a prompt, a brief, an AGENTS.md or CLAUDE.md, a doc or a skill |
| `references/loops.md` | You are working on notes, long work, wake-ups, or many agents side by side |
| `references/measuring.md` | You are running the scripts |
| `references/trial.md` | You want to test a design on a fresh agent |
| `references/field-notes.md` | You want the measurements behind this page |

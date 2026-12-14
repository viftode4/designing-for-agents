# Prompts, briefs, instruction files, docs and skills

An agent handed a description of how things stand reads it, answers the newest item and stops. An agent handed an outcome and a check works until the check passes. Whatever the text says, the agent does literally, on every run, for as long as the text is there.

## What an agent needs to work until done

An agent stops when nothing in front of it says the work is unfinished. The text that starts a run therefore has to say what should be true when the run ends, and how the agent will see that it is. The reason belongs there too, because the agent will meet judgment calls the text did not foresee and the reason is what settles them. What is already established or ruled out saves the run from finding it again. Tools are named with commands that can be pasted, and limits on scope, time or spend are stated where the agent will be when it reaches them.

The check matters most. Prefer one the agent can run and cannot pass by a shortcut: a test suite, an exact scorer, a number read from an outside service. Where the work has an outside measure, put it in the agent's own units next to who holds the best: its number, the holder's number, the gap. In the blind test at the end of this file, a reviewer counted a check on each goal in a rewrite's favour, because it told the agent when that goal was done.

Every line of this has to come from the system the text is for. A brief the agent never wrote, shown to it as its own, or a command the system does not have, makes a prompt that cannot be sent.

## Order

Text that is the same on every run usually goes first and text that changes goes last, so that a cache can reuse the first part. Whether that saves anything depends on how the harness matches, and harnesses differ.

One harness, Claude Code, was measured in one-request sessions in a scratch folder. The prompt was 9,253 characters of fixed text and then a last line. The first run wrote 12,987 tokens to the cache. A second run with the same fixed text and a different last line wrote 12,986 and read no more than the first had. A third run that repeated the first exactly read 26,130 and wrote nothing. Putting the fixed text after the changing line gave the same numbers as the first run. This harness matched whole blocks, so a prompt passed as one block was cached whole or not at all, wherever its stable part stood. What did carry over was a separate block. The same fixed text, passed as system text with the per-folder sections moved out of the system prompt, was read from cache in a second folder: 11,379 tokens read and 14,504 written on one run, 15,470 read and 10,413 written on the next. Other providers match a prefix token by token, and there a timestamp near the top would leave everything after it uncached. That case was not measured here. Find out how your harness matches before you reorder text for the cache.

Inside the changing part, the cause of the run comes first: the message that arrived, the check that fired, the task. In one measured wake prompt of 26,646 characters, the one-line event that caused the wake began 40% of the way in. Show the cause only where the system records it. A rewrite that guessed the cause from a message that arrived a minute before the wake was marked down for it.

## Size

Text that is always loaded is read again on every request by every agent that loads it. In the measured home, 1,000 tokens of it cost about 82 million tokens a day.

Writing text into the cache at the start of a session cost more than reading it. Over 24 hours the home ran 741 sessions and 16,949 requests, which wrote 42.6 million tokens to the cache, read 998 million and produced 6.4 million of output. At that provider's price ratios (input 1, cache write 2, cache read 0.05, output 5), writing was 51% of the total. The first request of each of the 729 new sessions wrote about 21,000 tokens before any work began, 19.4% of the day's total, and about 12,500 of those were not the wake prompt: the harness's own per-folder text, the home instruction file and a list of skills. Much of it was the same for every agent. In 254 new wake prompts the sentences found in at least 90% of them came to a median 10,554 of 21,275 characters. The harness listed 48 skills in every session, and in 7 days and 1,971 sessions 3 of them were called, 5 calls in all.

The remedy is that every line should be usable at the moment it is read. A line the agent can act on stays and goes next to where it is used: the budget left beside the work that spends it, the rule about recording attempts beside the log they go in. A line no agent can act on at that moment comes out. Material goes behind a command only when the command exists. "Money figures per goal: `money show`" can replace five lines repeated in every prompt in a system that has `money show`. In a system that does not, the lines stay, and the notes for the owner say what would have to be built to move them. Deleting a line an agent could act on because a command ought to exist leaves the agent without it, and what is not mentioned is not used.

Give each always-loaded text a size and hold it, so that adding a paragraph means removing one. Send standing background once per session, then one line saying where it is. When you take lines out of someone's text, list each removal for them one by one. A reviewer marked a rewrite down for summing up its cuts as "most of" a section and "the rest", because the owner could not see what had gone without comparing the files.

## What gets followed

- One task per run. A measured wake prompt asked for about forty things. The invitation to be bold changed nothing that could be measured.
- What the prompt ends on. In that prompt the only commands printed in full were the two that end the run, the sleep commands with their syntax, and they were used in nearly every run. In the blind test at the end of this file, both reviews preferred the rewrite that ended on starting the work, "Make your first action part of the work", over the one that ended on the commands to sleep.
- Advice that names no action does nothing: "be bold", "think bigger", "be proactive". If the behaviour matters, make it a default, show one example of it working, or put it in the check.
- A request to report something makes agents produce the thing to report. A line asking agents to name two things they had tried made them try things in order to name them.
- A disclaimer is an instruction too. Notes to agents that ended "information, not an assignment" were given by the agents as their reason for doing nothing. Notes that carried the owner's exact sentences, checked facts and a plain statement of what belonged to the agents were acted on within minutes.
- The owner's own sentence moves an agent more than a summary of it. One agent on what a normal run lacked: it "gets a summary of him and a queue". That held for notes that handed something over once. Two days later the standing wake text had filled with the owner's quotes and with lines that began with what the owner wants, and the harness mailed him a report of every turn an agent started by itself: 530 reports from two workers in 12 hours. His answer was that agents "should not be framed to me they should just do things for the goal towards the goal". Quote him in a note that hands work over. In text that stands for every run, say what the goal needs.

## Growth by patching

When something goes wrong the quick fix is one more sentence. After fifty fixes the prompt contradicts itself. One real prompt told its reader to disregard an earlier part of the same prompt.

- Fix the source line. Never add a line that overrides another line.
- A list of lessons at the top of every run makes agents careful and little else. In one home it had reached 148 rows. One agent said of it: "The Lessons block mostly made me careful, not curious." A lesson that keeps being needed should become a check, a default or a wrapper.
- A date inside a prompt is a sign that the text has become a log.

## Always-loaded files: AGENTS.md, CLAUDE.md, system prompts

These belong: how to build, test and run, as exact commands. A short map of where things are. Hard constraints that no tool enforces yet. The one entry point for everything else.

These do not: history and long quotations. Lists of lessons. Anything specific to one part of the tree, which goes in a file in that directory so it loads only there. A description of every tool, when the entry point's `--help` can give it.

Write an instruction as an action with its reason: "Run `make test` before committing; CI takes 20 minutes and fails on lint."

## Docs and skills

- Document at the point of use first: `--help`, error text, a comment at the top of a config file, the first screen of the README. That is where the agent is when it needs the information.
- Write in layers: a short index that is cheap to load, and detail that is loaded when needed.
- A skill's description is its trigger. Say what it does and name the situations in the words a user would type.
- Give commands that can be pasted, with real flags.
- If every reader would write the same helper, ship the helper.
- A skill is followed like a checklist. An earlier version of this one had a seven-part answer template and a testing step. Agents given it filled the template and added test plans to answers nobody had asked them for. Blind reviewers preferred the answer written without the skill in four of five tasks. If a skill shows a form, the form gets filled, so show one only when every answer needs it. The next version lost one task in five, and in that task the form was an example in this file.

## Briefing another agent

A subagent or a peer starts with none of your context, so the brief is all it has. It needs to know what you want back and what it is for, so that it can tell a useful answer from a complete one. It needs what you already established and what you ruled out, with the reason, or it will spend its run getting there again. It needs where to look and what it may change, if anything, and the shape of the answer you can use: its fields, its length and how much proof it should carry. It needs a point at which to stop, such as a number of calls, a time, or the first confirmed case.

Give it the material and leave out your conclusion. An agent handed a hypothesis tends to return it confirmed.

## A case: one wake prompt, rewritten and judged blind

This skill was tested twice on five tasks. In each round two answers were written for every task, one with the skill and one without, and a reviewer who did not know which was which scored both. In round two the answer written with the skill was preferred in four tasks (9.0 against 8.7, 9.3 against 8.3, 9.2 against 8.7, 9.1 against 8.5). The task it lost both times was rewriting a wake prompt of 814 words whose agents kept going back to sleep: 8.5 against 8.9 in round one, 8.2 against 9.3 in round two.

This file then ended with an example wake prompt of about 1,000 characters. It had never been run on agents. Both rewrites written with the skill copied its shape, down to its last line, which was the command that ends the run. In round one the rewrite also moved what it cut behind three commands the system did not have, and showed the agent a brief the rewriter had written as if the agent had written it. In round two it invented no commands, and with nothing to move text behind it deleted lines an agent could act on: the owner's whole message, including "stop asking each other for permission" and "If something is slow, find out why it is slow", the tools folder, the skills and the open pull requests.

The preferred rewrite, the same answer judged in both rounds, did the following:

- It kept every line an agent could act on and put each where it is used. The budget left, the free compute and a note about a tool that runs candidates unattended sat together under the goal they serve.
- It kept the owner's sentences and said what each means as an action whose result can be checked. "The boldest thing you can defend" became "the largest step whose result you can still check", with the example of trying the whole range when one try costs a minute. "If something is slow, find out why" became a kind of work to pick up.
- It allowed sleep only when the work waits on something outside the agent and nothing else can move, and said to wake on that thing.
- It ended on starting the work.
- It flagged its one new number and every reading of the owner's words as its own, and listed each removal.

The rewrite written with the skill was credited with things the other lacked: a check on each goal, a command printed for the first move, and notes asking the owner for the commands that score and submit a candidate, on the ground that the agents had run the only two commands the old prompt spelled out. The preferred rewrite printed no command for the work.

These scores are what two blind reviewers judged from reading the text. They are opinion. Neither prompt was run on agents, so nothing here measures what an agent would do with either.

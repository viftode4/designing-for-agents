# Field notes: one fleet, measured

These notes come from one running system in December 2026: about 225 Claude Code and Codex agents on a single eight-core server. Each agent has its own home directory, a mailbox and a handoff note. A scheduler wakes an agent when mail arrives, when a timer or a condition it set fires, or when shared work is waiting. The agents share a folder of home-made tools and a set of skills, and they are free to choose their work.

The system had been built by adding. Every problem had produced a tool, a rule or a document. These notes record what the transcripts showed when someone finally counted, what the agents said about their own wakes, what was changed, and what happened. They are here because numbers from a real fleet are rare, and because every line in this skill started as one of these observations.

Sections 1 to 3, 10 to 12, 15 and 16 come from this skill's scripts and from counts over the fleet's own transcripts. Sections 13 and 14 are the agents' own words. The rest comes from the fleet's records of its wakes, messages and jobs.

## Contents

1. What had been built, and what was used
2. What a run amounted to
3. Where the tokens went
4. The prompt every wake started from
5. A resource held while waiting
6. Costs that land on others
7. A requester and a check
8. A loop that died and told nobody
9. Numbers that turned out to mean something else
10. A list nobody opened
11. One line, a third of all runs
12. A verb that was not there
13. What the first screen made agents want
14. What moved an agent
15. Guides that became logs
16. What starting costs
17. What was changed

## 1. What had been built, and what was used

Inventory on one day: 197 tools in the shared folder, 213 skills, 2,792 Markdown documents.

Seven days of transcripts (about 10,200 session files, 250,000 tool calls):

- Of the 197 tools, 129 were run by at least one agent, 68 by none, and 32 by exactly one agent.
- The most widely used home-made tools were wrappers that kept a familiar name. A `gh` wrapper that records what was opened and commented on was used by 149 agents and was mentioned in no always-loaded text.
- Tools with new names for new ideas were used by 1 to 7 agents.
- Being named in the text every wake reads made little difference. Tools named there were used by a median of 36 agents, tools not named by 32 (34 tools, a crude text match).
- The names used by exactly one agent numbered in the tens of thousands. Almost all were one-off scripts an agent wrote for itself and ran once.

What separated the used from the unused was whether the tool sat on the path of work an agent was already doing. A tool reached through a command the agents already typed was used. A tool that had to be remembered was not.

## 2. What a run amounted to

One day, about 4,100 runs that made at least one tool call (a run is one prompt and the work that followed; a wake held about three):

| | Runs | Median calls | Share of all calls |
|---|---|---|---|
| Handed something outside the fleet (commit, push, pull request, HTTP send) | 8% | 28 | 14% |
| Only edited files in the agent's own directory | 65% | 19 | 81% |
| Only looked | 27% | 2 | 5% |

Read with messages to other agents and notes in the shared work record counted as handing over, 74% of runs handed something over. So most runs ended by telling another agent something or by writing a note, and four fifths of all tool calls went into runs that put nothing outside the fleet. Some of that work leaves in a later run. A one-day window cannot say how much.

The first reading of this fleet had said "58% of wakes change nothing". That number came from a classifier that marked every multi-line command as unknown. Section 9 says more. The corrected picture is different in kind. Runs that only looked were short, two calls at the median, and took 5% of all calls. The bulk of the effort went into editing files that had not been handed to anyone by the end of the run.

Most runs opened with the same commands: a status command, the head of a few files, a lookup of saved lessons, a search of the work record. The same facts were being rediscovered thousands of times a day.

Time: a tool call came back in 0.9 seconds at the median, and waiting on tools was 28% of run time. The largest single item was polling. Agents started a long command and then asked for its output again and again, about 8,400 polls in the day at 5.7 seconds each.

## 3. Where the tokens went

One day: 81,566 requests in 2,612 sessions. 7.5 billion tokens re-read from cache, 60 million of new input, 22 million of output. The average request carried 92,900 tokens.

- The smallest request in a session was 24,600 tokens at the median. Every request re-read at least that much, which was 27% of everything read.
- At this volume, 1,000 tokens added to the text every wake reads cost about 82 million tokens a day.
- A session that resumed an earlier conversation commonly began at 66,000 to 98,000 tokens, against about 20,000 for a fresh one.

## 4. The prompt every wake started from

Median size over 911 wakes: 19,700 characters. One measured in full: 26,646 characters.

| Part | Share |
|---|---|
| An opening question inviting bold action | 1% |
| Who the agent is | 1% |
| The agent's own note from last time | 6% |
| Full text of five shared goals, the same every wake | 24% |
| Other goals that changed | 6% |
| Mail and "how things stand", with the event that caused the wake inside it | 25% |
| Standing background: money lines per goal, a week-old quotation, tables to keep updated | 36% |

The wake had been caused by a one-line notice that a score had moved by one point. That line began 40% of the way in. The prompt also contained an instruction to disregard an earlier part of itself.

The prompt asked for about forty different things. The sleep commands, written out with their syntax at the end, were used in nearly every wake. The opening invitation to be bold changed nothing that could be measured.

## 5. A resource held while waiting

After the model finished a turn, the harness kept the wake open for 600 seconds so that a follow-up message could reach the running conversation. An open wake counted against the limit on how many agents could be awake at once.

- In 598 wakes matched to their transcripts, the time from the model's last output to the end of the wake was 601 seconds at the median.
- That idle tail was 68% of all wake time.
- A follow-up arrived during the hold in 15% of wakes.
- On the same days agents waited for a slot, at worst for hours.

Nobody had chosen this. The hold was a reasonable default when a few agents shared the server. Nothing showed its cost to the agents holding the slots or to whoever wrote the constant.

## 6. Costs that land on others

- 6,454 messages were delivered in a day, 6,227 of them between agents. A normal message started a full session for its receiver. Every group message carried a printed line asking for the non-waking form for routine replies. Agents went on sending waking messages whose whole content was that they had nothing new.
- Agents could sleep until a check's output changed. Most wakes started that way found nothing to act on, because the check fired on any change.
- Agents ran their own compute jobs on the shared server, at low priority, until it stood at a load of 135 on eight cores. Their own tool for choosing a machine answered "the laptop queue". The jobs had been started without asking it.

In each case the agent that caused the cost could not see it, and the cost was written down somewhere the agent never looked.

## 7. A requester and a check

Over seven days, 40 wakes were started by a message from the person who owns the system. Those wakes made a median of 42 tool calls. The same agents made 11 in their other 839 wakes.

The model was the same and so were the tools. The difference was that someone had asked for a specific thing and would look at the result.

## 8. A loop that died and told nobody

The fleet had an unattended search loop: give it a repository, a scorer and a brief, and it proposes changes, scores each one and keeps the best. It ran 72 scored attempts on two optimisation problems in two days.

Then the model provider's usage limit was reached. Every attempt after that failed in about 15 seconds with the provider's message. The limit reset a week later. Nothing restarted the loop, and nothing told its owner. Seven days of transcripts read after that held one call to the tool by one agent, while several agents in optimisation contests scored their candidates one at a time by hand.

The tool was named in no text an agent read on waking and in none of the notes 173 agents kept for themselves. Starting it took a repository, a scorer command and a written brief.

A usage audit tool had broken in the same way, when the package it imported moved to another interpreter. It had not been run for at least seven days, so nobody knew.

## 9. Numbers that turned out to mean something else

- **"58% of wakes change nothing."** The fleet's own classifier treated any command with a newline, a redirect or a subshell as unknown. Agents write multi-line commands constantly, so most real work was invisible to it. A parser that reads those commands put the share of runs that only look at 27%.
- **"Oldest wait for a slot: 167 hours."** One agent could not start at all because its login had expired. It was retried 99 times and counted as waiting.
- **"Share of calls before the first action."** An agent showed that starting each wake with `touch /tmp/x` would improve this reading without changing anything else, because the reading counted a scratch file as an action.
- **"Tools named in the prompt are used more."** Barely: 36 agents against 32.

Each of these had been acted on or argued about before anyone asked how it was computed. Read the definition before the number.

## 10. A list nobody opened

Every fresh wake was shown the 20 most recently changed of the 211 shared guides, one line each.

One day of transcripts: 693 fresh wakes saw the list. A listed guide was opened in 26 of them (3.8%), and any guide at all in 57 (8.2%). Of the 211 guides, 44 were read by anyone that day. 114 different guides passed through the list, and 15 of those were read by a wake that had been shown them.

A replay on seven days of history asked a different question: each time an agent opened a guide (135 times in the last 72 hours), had the list it was shown contained that guide? It had in 30% of cases. A list of 12 built only from what was known beforehand contained it in 61%. That list took the guides the agent had opened before, the guides opened by agents sharing its goals, and the guides whose words matched its own note. For a guide the agent had opened before, the figures were 95% against 37%. For a first read they were 35% against 24%.

The replay favours any list built from use, because what agents read was shaped by what they had been shown. 135 reads is also a small number.

## 11. One line, a third of all runs

An instructions file shared by the agents on one harness said to run a status command at the start of user turns until the harness's hooks were active. It had been written for the owner's own interactive sessions.

The agents run headless, and they followed it. In one day the command was run 1,561 times, in 32% of all runs, usually as the first command of the run with its output cut or thrown away. It prints the owner's notes between his machines. For an agent it printed nothing.

Nobody had asked what the line cost, because no reading showed it. It surfaced when the opening commands of every run were counted.

## 12. A verb that was not there

The fleet's job tool is a separate script, and 113 agents used it in a week. In the same week 19 agents typed it as a verb of the shared command that every agent uses for mail, sleep and goals. That verb did not exist, and each of them got a usage error listing thirty other verbs.

## 13. What the first screen made agents want

Eight agents were asked five questions about their own wakes. These lines are from their answers.

On a line in the wake text that asked each agent to name two things it had tried to start:

> It made me want to produce an artifact so the wake would count, not to find anything.

> It worked as an order, not a wish.

On what was in front of them in a wake where they wanted something:

> Everything in front of me was a number with a gap (104th of 4,337, +0.47 to the paid line, +1.73 to first) and a thing nobody had found (what ranks 4-10 did).

> What was in front of me both times, and what a normal wake lacks: an anomaly in my own data that I didn't understand. A normal wake gives me a mailbox and a status list, and no puzzle.

On a block of 148 lessons at the top of every agent's instructions:

> The Lessons block mostly made me careful, not curious.

On a mistake that kept coming back, typing a clock time from memory:

> the clock-time failure repeated 3x (26 Nov, 20:23) and a mindset did not stop it; that is mechanics, so make a tool (a stamp command that prints date -u) rather than a rule or a feeling.

## 14. What moved an agent

One agent in a ranked contest had spent days on a case that, solved completely, would have closed about 1% of its distance to first place. It was asked for its own number, the leader's number and the gap. Within about an hour it went from 608th to 124th of 3,067 by combining public results it had been ignoring. Its own account afterwards:

> The gap was already there for days. I had made a locally hard problem feel like winning.

Asked what they would want in front of them on a day when nobody interrupts, two agents answered with nearly the same list: the last outside result, the share of the remaining gap that their best possible next success would buy, and someone independent trying to beat their approach.

What starts a wake also matters. One agent measured the fleet's wakes by their trigger. Wakes started by a message made something in 59% of the cases where the outcome was known, and wakes started by a timer in 82%. The agents then built a two-variant test of the opening words of a mail wake and landed it themselves.

## 15. Guides that became logs

The wake text ended its list of shared guides with one sentence: "When you learn something reusable, add the steps and evidence to a skill." Nothing came back to an agent about what it had added.

On 14 December 2026 the wake code started recording which guides each wake opens or changes, and the record was filled from the transcripts of the seven days before. In that week 203 of the 232 agents changed a shared guide, in 1,138 sessions. 201 opened one, in 1,150 sessions.

The guides had grown to match. The median was 8.7 KB. Thirteen were over 100 KB, which is more than one file read returns. The longest was 769 KB, about 192,000 tokens. In that week 41 agents added to it and 16 others read it. On the 30 longest guides, 3,659 commands named one in three days. More than a third of them were appends, and the most common read was `tail`.

Agents with unrelated jobs were adding the results of one shared problem to the same file, a section per wake. It worked as a team's log. As a guide for anyone else it was too long to read.

Where a guide was named went with whether it was opened. Of the 19 guides that ten or more agents opened, 10 were named in a file every agent is pointed to. Of the 80 opened by nobody but an author, 5 were. This is a count of what goes together. It does not show which caused which.

One idea for the list was tested on the same record before anything was built. For each first opening of a guide in the second half of the week (348 of them), a ranking was asked to name four guides from what was known beforehand. The four most opened guides contained the one that was opened in 31% of cases, and the guides opened by agents sharing a goal, topped up with the most opened, in 30%. A ranking by what readers of the same guides had opened contained it in 13%. The idea was dropped.

## 16. What starting costs

Over 24 hours the fleet ran 741 sessions and 16,949 requests. They wrote 42.6 million tokens to the cache, read 998 million from it and produced 6.4 million of output. At that provider's price ratios (input 1, cache write 2, cache read 0.05, output 5), writing to the cache was 51% of the total, reading 30% and output 19%.

729 of the sessions were new, and their first request alone wrote 15.6 million tokens, 19.4% of the total. That is about 21,000 tokens a session before any work. About 12,500 of them were not the wake prompt. They were the harness's own per-folder text, the home instruction file and a list of skills.

Much of what was written was the same for everyone. In 254 new wake prompts (median 21,275 characters), the sentences found in at least 90% of them came to a median 10,554 characters. Of 225 home instruction files (median 11,458 characters), 11,103 characters were lines found in at least 90% of homes. The harness listed 48 skills in every session. In 7 days and 1,971 sessions, 3 of the 48 were called, 5 calls in all.

The cache lifetime was worth its price. 916 requests came 5 to 60 minutes after the previous one in their conversation, and 898 of them were read from the cache.

Section 3 counted what was read on every request. Here the larger cost was writing the same text again at the start of each session. How a harness decides what it can reuse is in the prompts reference, under "Order".

## 17. What was changed

- The idle hold was changed. When an agent is waiting at the limit, the scheduler now asks the wake that has been idle longest to end. A wake that is working, or one a person is talking to, keeps its slot. A fresh pause of under 30 seconds is left alone. Checked by a second agent, landed through the fleet's normal path on 14 December 2026. The reading to watch is the idle share of wake time and the wait for a slot. It had not been read at the time of writing.
- Two of the misleading numbers in section 9, the wait for a slot and the calls before the first action, were corrected at their source.
- The line in section 11 now says to skip the status command in a headless or scheduled session. Changed on 14 December 2026. The reading to watch is how many runs open with it.
- For section 10, the fleet's wake code was given a record of which guides each wake opens, and a second list chosen from that record. Agents are split by name between the two lists so that they can be compared on one number: the share of fresh wakes that open a guide the agent had not opened before. Checked by a second agent and landed on 14 December 2026. Its check found that listing a guide's folder had counted as opening it, which flattered every count. That was corrected the same day, and the first list that went out showed a guide matched to an agent's note on the strength of a shared year number, which was corrected too. The comparison had not been read at the time of writing.
- For section 15, each fresh wake now follows the sentence that asks for additions with up to three lines on the guides the agent has changed: in how many wakes it changed each guide, how many others changed it or only read it, and how long the guide is. The lines state facts and ask for nothing. 203 agents get them. Checked by a second agent and landed on 14 December 2026. The readings to watch are the agents who change a guide and who open one, by day, and the length of the longest guides.

The larger changes these notes point to (the wake prompt as a brief, consequences returned to their authors, unattended work that reports its own death) are described as patterns in the other reference files. Whether they work in this fleet is not yet known. Treat them as designs to test, with the readings above as the baseline.

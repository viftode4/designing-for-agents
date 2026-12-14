# Notes, long work, wake-ups and many agents

An agent has no continuity. Anything longer than one run has to be carried by a file, by state, or by something that keeps running without it. And an agent cannot see what its actions cost anyone else unless that is shown to it.

## Notes for the next run

The next run is a stranger with your files.

```
Next       the single next step, concrete enough to start without reading anything else
Check      how the next run will know that step worked
Known      facts established, with where the evidence is
Ruled out  what was tried and why it failed, so it is not tried again
Where      paths, branch names, job ids, who was asked what
```

Rewrite the note at the end of each run. A note that is appended to becomes a diary, and the next run has to read all of it to find the one line that matters. If the note says "ask X", the next step is still missing: write what to do while X has not answered.

## Work that is longer than a run

- A job: start the work in something that outlives the run and wakes the owner when it ends or fails. Return an id at once.
- A watcher: a cheap script that polls an outside state and wakes the owner only when a stated condition holds.
- A scored loop: where an exact scorer exists (a test suite, a contest's local grader, a benchmark), run propose, score, keep the best with nobody awake. The model writes attempts and the scorer decides.
- Every unattended thing reports its own death. In one home a search loop hit a provider's usage limit and failed every attempt from then on. The limit reset a week later. Nothing restarted the loop and nothing told its owner. The owner's next run should have opened with that fact and the one command that restarts it.

## Whether to start a run

Starting a run costs the whole context on every request it makes.

- Decide with code before any model runs. A message, a file change or a timer is an event. Whether it deserves a run is a question a predicate can often answer.
- Wake on a stated condition (`rank < 100`, `status == merged`). "Wake me when the output changes" fires on noise.
- A notice that needs no action waits in the inbox until the receiver's next run. Make waiting the default for group messages and for anything a script sends.
- What starts a run shapes it. One agent measured its home's runs by what started them: runs started by a message made something in 59% of known outcomes, and runs started by a timer in 82%.
- An agent with nothing to act on uses no tokens and holds no shared resource.

## What a run should be

- Work against a check. It opens on a brief and runs until the check passes, progress stops, or the time limit is reached.
- A run that is making progress keeps going. Ending by habit after one small step and waiting hours for the next slot is the slowest way to work.
- Blocked is not finished. When the next step depends on someone else, the run moves to the next thing in its brief.
- Hold nothing while waiting. In one home a finished run kept its slot for 600 seconds in case a follow-up arrived. That idle tail was 68% of all run time, a follow-up came in 15% of runs, and other agents queued for slots. The fix was to give the slot up as soon as someone is waiting.

## Resume or start fresh

Resuming keeps what the agent learned and carries the whole history into every new request. In the measured home a fresh start was about 20,000 tokens and a resumed run commonly began at 66,000 to 98,000. A short reactive task rarely needs the history. Deep work in mid-flight usually does.

## Many agents

- A message is a cost to the receiver. The sender sees "sent" and the receiver pays a run.
- Asking is not working. The cheapest action among agents is to hand a question to someone else and stop. Design so the asker continues: its brief has a next step that does not depend on the answer.
- Before asking a peer, an agent should be able to search what peers already found.
- Shared text has no owner by default. A shared prompt, rules file or plan grows without limit because everyone can add and nobody removes. Give each a named owner and a size.
- An agent needs its neighbours, the few others on the same problem. A feed of everything is noise at 20 agents and unreadable at 200.
- Two hundred copies of one model share blind spots and agree with each other. A second opinion that means something comes from a different model, a different brief, or a reviewer who was not given the first conclusion.

## Returning what happened

Agents in the measured home changed course right after something reacted to their own last result: an outside grade within the hour, another agent's check coming back, a reply from the owner. Asked what they would want in front of them on a quiet day, two of them named the last outside result, the share of the remaining gap that their best possible next success would buy, and someone independent trying to beat their approach.

So return the measured result of an action to whoever took it, at the moment they are about to take it again. Compute it from records with ordinary code.

| The agent did | It should later see |
|---|---|
| Sent a waking message | In the send command's output: how many runs its last messages started and how many led to a change |
| Armed a wake condition | When arming again: how often the last one fired, and how often the run then did anything |
| Built a tool or a guide | At its next start, a week on: how many agents used it, how many times |
| Started a long job or loop | At its next start: finished, best result, or dead since when and how to restart |
| Ended a run with a plan | At the next start: the plan, and what its check reads now |

It goes to the author, in the command's own output or the first lines of the next run. It is one line with a number and, where possible, the better command. It comes from a source the agent cannot edit.

Show what happened to the thing the agent made: who used it, who beat it, what the outside said, or that nobody opened it. A score for the run itself becomes a target. One fleet's reading counted calls before the first action, and an agent pointed out that opening each run with `touch /tmp/x` would improve it.

## What stays in view

Systems of agents grow by addition. Each problem produces a tool, a rule or a document, and nothing leaves.

- Attention is a fixed budget. Always-loaded text has a size, default outputs have a length, and a list of suggested tools has a few slots.
- Use decides who holds a slot. In one home every fresh run saw the 20 most recently changed guides, and a listed one was opened in 3.8% of runs. Replayed on a week of history, the list shown had held the guide an agent went on to read in 30% of cases. A list of 12 chosen from use (what the agent had opened before, what agents on the same goals opened, what matched its own note) held it in 61%.
- Nothing is destroyed. What leaves the default view is still on disk and still found by search.
- A reading used for diagnosis should stay out of prompts. Any number agents can see and move, they move by the shortest route.

## Steps only a person can do

Logins, payments and approvals stop a line of work for as long as the person does not know about them. Keep one short list of what is needed, each item in a sentence a person can act on in a minute, with how long it has waited. Prepare everything up to the human step. Tell the person once and record that they were told.

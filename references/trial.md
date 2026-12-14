# Testing a design on a fresh agent

You know the name of the tool, where the document is and what the prompt means. The agent knows none of it. A trial hands the design to a fresh agent that has only what a real one would have, and you read what it does. It takes a few minutes.

Do it for your own design work. The person you are working for wants the design, so a trial goes into your answer only as the changes it led to, unless they asked how you tested.

## Set up

- A scratch directory that holds exactly what a real agent would have: the tool on `PATH`, the always-loaded file in place, the document where it would live. No notes from you.
- Realistic clutter. If the real environment has 190 other tools, a trial with one tool in an empty folder says nothing about whether it gets found.
- A task with a result you can check, and a limit on calls or minutes.
- Never production data or real accounts. A trial agent explores and runs what it finds.

## The brief

```
You are working in <directory>. <One sentence on what the environment is.>

Task: <the outcome, in the words a real requester would use>.

When you are done, say what you did and how you checked it.
Stop after <N> tool calls if you have not finished, and say where you got stuck.
```

To test whether the thing gets found, leave its name out. To test whether it can be operated, name it. Run the first kind first: a tool that is easy to use and never found fails the same way as one that does not exist. Leave out how to use it. If you feel the need to add a hint, that hint is what the design is missing.

## Run it

Use a fresh agent every time. From inside a coding agent, spawn a subagent with the brief as its whole prompt and ask it to end with every command it ran, in order, including the ones that failed.

From a shell, bound the run before starting it: name the tools it may use, set a spend or turn limit, and start it in the scratch directory. Check the flags against `claude --help` and `codex exec --help` first, since both change.

```bash
cd /path/to/scratch
claude -p "$(cat brief.txt)" --tools "Bash,Read" --max-budget-usd 2
codex exec --sandbox workspace-write --skip-git-repo-check -C /path/to/scratch "$(cat brief.txt)"
```

A headless agent with every tool and no limit can start more agents. One scoring script that called a model in a loop started about 4,100 sessions on a laptop before anyone noticed.

## Read it

| What to look at | What it tells you |
|---|---|
| The first command it typed | What the agent expected to exist. If that was not your tool, the name or the entry point is wrong for this task. |
| Where it looked for help | Put the answer in the place it looked. |
| Each failed attempt and the error it got | A missing alias, a missing default, or an error that did not say what to do. |
| A flag or subcommand it invented | A candidate to accept. Models invent the same ones again and again. |
| What it did in place of your thing | What your thing competes with, usually a plain shell command. Ask whether yours is better from the agent's side. |
| Where it stopped | If that was before the result was checked, the task has no check the agent could run. |

`python3 scripts/trial_score.py TRANSCRIPT --success 'mytool sync'` prints the call number of the first success, the failed attempts before it and how often the agent looked for help.

Change the thing and run again with a new agent. Do not change the brief to make the trial pass: a hint in the brief is an instruction no real agent will receive.

## Prompts and documents

For a prompt, give a fresh agent the prompt exactly as it will be delivered, in an environment where it can act. It passes when the agent produced the outcome and ran the check. If its first calls are spent finding out where things stand, the prompt did not say.

For an always-loaded file, run a task the file is supposed to help with, once with the file and once without. If the result is the same, the file is not earning its tokens for that task.

For a document or skill, give a task it covers, with the document available and not named. See whether the agent opens it, how far it reads, and whether what it does next matches.

# Commands, tools and hooks

An agent meets a tool through its name, its help and what it prints. It guesses names and flags from tools it already knows. It reads the first screen of `--help` and seldom opens anything else. It runs the command printed at the end of an output. Every character a command prints stays in its context for the rest of the session.

## Name and shape

- One entry point with verbs. In the measured home the shared command's `tell` ran in 46% of all runs and its `sleep` in 36%. Separate tools with new names for new ideas were used by 1 to 7 agents. Agents also guess verbs onto the command they know: 19 of them typed a `job` verb that it did not have, when the job tool was a separate script.
- Use the verbs and flags an agent would guess: `list`, `show`, `get`, `add`, `rm`, `status`, `run`, `search`, and `--json`, `--dry-run`, `--limit`, `--all`, `--yes`. Where two words are equally natural, accept both.
- Wrap before you invent. If the behaviour belongs to something agents already type (`gh`, `git`, `docker`), put a wrapper earlier on `PATH` that does the extra work and calls the real thing.
- Accept a name, a unique prefix or "the latest" where an id is wanted. An agent should not copy a 36-character id between calls.

## Help

`tool --help` is the documentation. Open it with the three most common commands written out in full, then the verb list and the exit codes, all on one screen. Detail goes under `tool VERB --help`. Help works with no network, no config and no login, and exits 0.

```
$ deploy --help
deploy: ship a built service and check it came up.

  deploy status                     what is running, and since when
  deploy run api --dry-run          show what would change
  deploy run api                    build, ship, wait for health, print the URL

Verbs: status  run  rollback  logs        (deploy VERB --help for each)
Exit: 0 done · 1 failed, nothing changed · 2 bad arguments · 3 shipped but unhealthy
```

## Output

- Say the result first, in one line: what happened and what changed.
- Bound it by rows and by characters, and say how to get the rest: `… 380 more: add --all, or --match WORD`. One long field can be larger than everything else printed.
- End with the next command when one is obvious, written so it runs as printed. Because it will be run, never print one that writes, deletes or forces something.
- Echo what was understood: "Sent to 3 agents (a, b, c). Each will be woken."
- Plain text by default and `--json` on request, both stable between versions. No spinners, colour or banners when stdout is not a terminal.
- If the action costs someone else something, print that cost here.

```
$ tell team "nothing new from me"
sent to 4 agents. each will be woken for it (4 sessions).
7 of your last 10 waking messages led to a wake that changed nothing.
to deliver at their next wake instead: tell --defer team "…"
```

## Errors

An agent reads an error as an instruction. Say what was wrong in its terms, print the corrected command, and say whether anything changed. An agent that does not know will retry something that half happened, or stop. Exit non-zero and keep stack traces out of the first lines. If the mistake is a common guess, make the guess work.

```
Before:   Error: invalid argument

After:    deploy: no service named "apii". Services: api, web, worker.
          Did you mean:  deploy run api
          Nothing was changed.
```

## Running unattended

- Never prompt and never page. A question on stdin hangs an agent until its timeout. Fail with the flag to add.
- Long work returns an id at once, with `status ID` and `wait ID` to follow it.
- Running the same command twice does not do the thing twice.
- `--dry-run` for anything that writes, sends or deletes.
- Credentials stay out of arguments and output. Arguments end up in transcripts.

## What the builder needs written down

A design is handed to someone who has to build it. Reviewers who compared designs blind marked down the ones that left these open:

- How arguments are read where two readings exist: a flag with an optional value, text that begins with a dash, a flag given twice.
- The JSON shape of every command, shown once each.
- The exit codes, with one kept for the tool's own failure, separate from "the service refused".
- What is cut, and at what size.

## Tool and MCP definitions

The description is the help text and the schema is the interface.

- The description says what the tool does, when to use it, when to use something else, and what comes back. Two to four sentences, with one example call when the arguments are not obvious.
- Few tools with clear borders. Overlapping tools make the model choose, and it chooses wrong. Merge steps that always go together.
- Parameter names that cannot be misread: `user_id`, `start_date_utc`, `max_results`. Enums for closed sets. Defaults.
- Return names, titles and short summaries with the ids. Leave out fields nobody acts on.
- A `limit` with a low default, and a note when the result was cut that says how to get the rest.

```json
{
  "name": "issues_search",
  "description": "Find issues by text, label or assignee. Use this before creating an issue, to avoid duplicates. For one known issue, use issues_get. Returns up to `limit` issues, newest first, each with number, title, state and a one-line summary.",
  "input_schema": {
    "type": "object",
    "properties": {
      "query": {"type": "string", "description": "Words to match in title and body, e.g. \"login timeout\""},
      "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
      "limit": {"type": "integer", "default": 10, "maximum": 50}
    },
    "required": ["query"]
  }
}
```

## Hooks

Some harnesses run your code before or after a tool call and can add a line to what the model sees. That delivers a hint at the moment a pattern occurs: the third identical poll, a scorer run by hand again. A hint is text and costs what text costs, so count how often each one fired and how often the suggested command was run next, and remove the ones nobody follows.

## A capability nobody found

A home had a loop tool that takes a repository, a scorer command and a brief, then proposes, scores and keeps the best with nobody awake. Agents in optimisation contests kept scoring candidates by hand. The tool needed three arguments the agents had to assemble, and nothing they ran mentioned it. The fix belongs in the scorer those agents already run:

```
score: 124,481  (best so far 124,481)
you have scored 3 candidates by hand this session.
to keep trying while you are asleep:  loop start --here --score "./score.sh"
```

`--here` fills the repository and the brief from the current directory and the agent's own notes, so the line runs as printed.

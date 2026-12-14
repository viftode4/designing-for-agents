# Public guidance: where this agrees, where it differs, what it leaves out

Read on 14 December 2026. Figures are as each source reports them. Most vendor figures come from internal evaluations with no published method, so treat them as direction, not as measurements you can reproduce.

## Contents

1. Sources
2. Where the sources disagree
3. What they do not cover
4. Examples worth copying

## 1. Sources

### Tools

- Anthropic, "Writing effective tools for agents — with agents" (11 Sep 2025). https://www.anthropic.com/research/writing-tools-for-agents
  More tools do not always give better outcomes. Prefer tools shaped like a task (`search_contacts`) over thin wrappers around endpoints. The same result returned 72 tokens in a concise format and 206 in a detailed one. Names in place of UUIDs improved retrieval. Claude Code caps a tool response at 25,000 tokens.
- Anthropic docs, "Define tools". https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools
  Detailed descriptions, at least three or four sentences: what it does, when to use it, what comes back.
- Anthropic, "Code execution with MCP" (4 Nov 2025) https://www.anthropic.com/research/code-execution-with-mcp and "Introducing advanced tool use" (24 Nov 2025) https://www.anthropic.com/research/advanced-tool-use
  58 MCP tools cost about 55,000 tokens of definitions. Loading tool definitions on demand raised accuracy from 49% to 74% in one reported case. Example inputs raised accuracy on complex parameters from 72% to 90%.
- OpenAI, "Function calling". https://developers.openai.com/api/docs/guides/function-calling
  Aim for fewer than 20 functions at the start of a turn. Make invalid calls impossible in the schema. Keep arguments the code already holds out of the schema.
- Yang et al., "SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering", arXiv 2405.15793. https://arxiv.org/html/2405.15793
  The best public measurement of interface design for agents. A purpose-built interface beat a plain shell by 10.7 points on SWE-bench Lite. Ablations: removing the edit-time lint check cost 3 points; a 30-line file viewer scored lower than a 100-line one, and so did showing the whole file; a search that returned results one at a time scored lower than having no search tool. After one failed edit, the chance of eventual success fell from 90.5% to 57.2%.
- RAG-MCP, arXiv 2505.03275. https://arxiv.org/abs/2505.03275
  Retrieving the relevant tools first gave 43% tool-selection accuracy against 14% with all tools loaded (abstract).

### Context and prompts

- Anthropic, "Effective context engineering for AI agents" (29 Sep 2025). https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
  Aim for the smallest set of high-signal tokens. Recall drops as context grows. A few canonical examples beat a list of edge cases. For long tasks: compaction, a notes file, sub-agents that return short summaries.
- Chroma, "Context Rot" (14 Jul 2025, a vendor report). https://www.trychroma.com/research/context-rot
  Across 18 models, performance fell with input length in every experiment.
- Anthropic docs, "Prompt caching". https://platform.claude.com/docs/en/build-with-claude/prompt-caching
  The cached prefix must be identical. Order is tools, system, messages. A timestamp in the prefix, unstable key order, or any change to tool definitions silently loses the cache. Reads cost a fraction of base input and writes cost more than base input. Check the current price list before you set weights in `context_cost.py`.
- Anthropic, "Best practices for Claude Code". https://code.claude.com/docs/en/best-practices
  Write in an instruction file only what the agent cannot find by reading the repository. An instruction that keeps being missed belongs in a hook. Give the agent something it can run that comes back pass or fail.
- OpenAI, "Harness engineering" (11 Feb 2026). https://openai.com/index/harness-engineering/
  "Give Codex a map, not a 1,000-page instruction manual": about 100 lines that point into versioned documents. Anything the agent cannot reach in context while running does not exist for it. Lint errors are written to carry the fix into the agent's context.
- AGENTS.md. https://agents.md/
  Plain Markdown, no required fields, the nearest file wins.
- Gloaguen et al., "Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?", arXiv 2602.11988. https://arxiv.org/html/2602.11988
  Context files did not generally improve task success and raised cost by more than 20%. Generated files slightly lowered success. Files written by developers gave a small gain that was not significant. Instructions were obeyed when present, but overviews did not speed up finding files.
- llms.txt. https://llmstxt.org/
  A small Markdown index, with detail fetched only when needed.

### Loops and many agents

- Anthropic, "Building effective agents" (19 Dec 2024). https://www.anthropic.com/research/building-effective-agents
  Keep formats close to natural text. Requiring absolute paths ended a class of path mistakes. More time went into tools than into the prompt.
- Anthropic, "How we built our multi-agent research system" (13 Jun 2025). https://www.anthropic.com/research/multi-agent-research-system
  A brief needs an objective, an output format, guidance on tools and sources, and clear task boundaries. Agents use about four times the tokens of chat, and multi-agent systems about fifteen times. Early failures included 50 subagents for a simple query and agents distracting each other with updates.
- Anthropic, "Effective harnesses for long-running agents" (26 Nov 2025). https://www.anthropic.com/research/effective-harnesses-for-long-running-agents
  Compaction alone is not enough. The first session writes a long list of failing checks and a progress file. Each later session does one item, commits and updates the notes.
- OpenAI, "A practical guide to building agents" (7 Apr 2025). https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf
  Start with one agent. Overlap between tools matters more than their number.

### Command lines

- Command Line Interface Guidelines. https://clig.dev/
  Data on stdout, messages on stderr, a `--json` form, no prompts without a terminal.
- InfoQ, "Keep the Terminal Relevant: Patterns for AI Agent Driven CLIs" (8 Aug 2025). https://www.infoq.com/articles/ai-agent-cli/
  A non-interactive mode, exit-code ranges, output as a contract, dry runs. It is opinion and was not measured.

### Skills

- Anthropic docs, "Skill authoring best practices". https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
  Only the name and description are always loaded. The body loads when the skill is used and other files on demand. Write evaluations before writing long documentation.

## 2. Where the sources disagree

Knowing these saves you from applying one source as law.

| Subject | The disagreement | This skill's position |
|---|---|---|
| Description length | "Extremely detailed" descriptions, against 55,000 tokens of definitions for 58 tools. Both vendors now load definitions on demand. | Detailed for the few tools that are always loaded, an index for the rest. |
| Examples | Anthropic reports 72% to 90% from example inputs. OpenAI warns that examples can hurt reasoning models. | Test on your model. |
| Instruction files | agents.md suggests a project overview. The ETH study found overviews did not help. Anthropic's guide agrees on overviews and sets a 200-line limit. | Commands and constraints, no overview. Move anything repeated into the environment. |
| Emphasis | One guide calls capitals and IMPORTANT outdated. Other vendor documents still use them. | Say why an instruction matters. |
| Context size | One source calls context scarce and recommends sub-agents. Another says million-token windows make that outdated. | Smaller still wins, by the measurements (Chroma, and the re-read cost in any transcript). |
| One agent or many | A reported 90% gain on research tasks, against "one agent first" and fifteen times the tokens. | Start with one. Add agents for work that splits cleanly. |
| CLI or MCP | "A CLI is usually the easiest way in", against "MCP from day one". | Whichever the agent already has a habit for. |

## 3. What they do not cover

The public guidance is about one agent, or a lead agent with subagents, working for one session. These subjects have little or nothing written about them, and they are what `loops.md` and `field-notes.md` are about:

- What starts a run, and what it costs to start one for nothing.
- Resources held while an agent waits.
- What one message between agents costs the receiver.
- Peers that live in a shared environment for weeks, as opposed to a lead and its helpers.
- How to tell from transcripts whether a tool is used at all. Sources say "read the transcripts". None gives a method to count.
- How an agent finds a tool that already exists before it builds its own.
- Handoff notes beyond one coding recipe.

## 4. Examples worth copying

| What | Weak | Better | Source |
|---|---|---|---|
| An error | `{"code": "RESOURCE_NOT_FOUND", "status": 422, "message": "Invalid value"}` | "Resource Not Found: Invalid `userId`", the reason, two valid ids, and "Call user_search()" | Anthropic, writing tools |
| A cut-off result | Everything, or a silent cut | "Found 2,847 transactions. Showing first 3." Then a summary and three calls that would narrow it | same |
| A parameter | `user` | `user_id` | same |
| Empty output | Nothing printed | "Your command ran successfully and did not produce any output." | SWE-agent |
| A large search | All the hits | Above 50 hits, a request to narrow the query | SWE-agent |
| A schema | `toggle_light(on: bool, off: bool)` permits invalid calls | `submit_refund()` takes no `order_id` because the code already holds it | OpenAI, function calling |
| A skill description | "Helps with documents" | "Extract text and tables from PDF files, fill forms, merge documents. Use when working with PDF files" | Anthropic, skill authoring |
| A task | "fix the login bug" | The symptom, the directory, and "write a failing test that reproduces it, then fix it" | Claude Code best practices |

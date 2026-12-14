---
tags: [designing-for-agents]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I'm about to write a small CLI called `tix` that our coding agents (Claude Code and Codex, running unattended in CI and in overnight sessions) will use to work with our internal ticket tracker: list tickets, read one, comment, change status, create. Before I write any code I want the design: the command surface, the full --help text, and exactly what `tix list` prints and what a failed `tix comment` prints. Save it as design.md.

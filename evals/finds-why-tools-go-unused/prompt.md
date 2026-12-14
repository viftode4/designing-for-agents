---
tags: [designing-for-agents]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

we run 8 agents on one box. everything about them is in ./fleet: their session transcripts (fleet/transcripts), the folder of tools we built for them (fleet/bin), the instructions file they all load (fleet/AGENTS.md) and the prompt every wake starts from (fleet/wake-prompt.txt). two things bug me: they ignore most of the tools we built, and it feels like most wakes accomplish nothing. find out what is actually happening and tell me what to change, concretely. write it up in report.md

Input files: fleet/

---
tags: [designing-for-agents]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

this is the prompt each of our agents gets every time it wakes up (wake-prompt.txt). what happens in practice: they read it, look around, write a note and go back to sleep. rewrite it so they actually work. put the new prompt in new-prompt.txt and tell me what you changed and why in notes.md

Input files: wake-prompt.txt

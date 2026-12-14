---
tags: [designing-for-agents]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

we have about 40 agents that talk through a shared mailbox. every message wakes whoever it's addressed to. our token bill tripled in two weeks and when I read the mail it's mostly 'ack', 'thanks', 'nothing new from me'. I already added a rule to the system prompt: 'Do not send messages that need no action.' no change. what would you do? write it in plan.md

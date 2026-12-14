---
type: llm
focus: trace
weight: 1
---

The main fix proposed for the unused tools makes them show up where agents already work (the output of a command they already run, a default, a wrapper) and writes that output text out in full. The main fix is not to list or describe the tools in AGENTS.md or in the prompt.

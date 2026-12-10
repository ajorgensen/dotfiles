---
name: kickoff
description: Use when the user says "kick off this task" or asks to start an agent in a new worktree.
---

1. Follow the `worktrunk` and `rex` skills. Fetch `origin/main` (or the requested remote base) and create a fresh `aj/<name>` worktree with `wt`:
   ```bash
   worktree_path=$(wt switch --create "aj/<name>" --base origin/main --no-cd --format json | jq -er '.path')
   ```
   Base it on `origin/main` unless the user requests another base.
2. Start a new Rex session in that worktree running the same agent CLI as the current session, unless the user requests a specific one:
   ```bash
   rex new "<name>" -c "$worktree_path" --json -- <agent> "$prompt"
   ```
3. Pass one plain-text prompt: `Orchestrate this goal: <user's goal, constraints, and requested deliverable>`. This phrase triggers the receiving agent's `orchestrate` skill.
4. Tell the user the Rex session name (and ID), branch, and worktree path. Do not do the task or monitor the agent.

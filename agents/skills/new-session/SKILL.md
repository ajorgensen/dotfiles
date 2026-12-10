---
name: new-session
description: Use when the user says this is a new session
---

First check to make sure you are in a Rex session by looking at `$REX_BLOCK`.

If you are in Rex, rename the session using `rex session rename <name>` (run outside the sandbox — `rex` and its local server socket are blocked inside the sandbox), and then continue with the user's request:

- If the user gave context or a task, name the session based on their ask.
- If the user did not give any context, use the current git branch name (`git branch --show-current`).

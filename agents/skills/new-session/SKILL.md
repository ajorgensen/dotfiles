---
name: new-session
description: Use when the user says this is a new session
---

First check to make sure you are in a Rex session by looking at `$REX_BLOCK`.

If you are in Rex, rename the session based off of the user's ask using `rex session rename <name>` (run outside the sandbox — `rex` and its local server socket are blocked inside the sandbox), and then continue with the user's request.

# Council reference

## Panelists

Pass one `--seat` per agent, including the moderator. Use at least two agents. Pick the moderator with `--moderator HANDLE`. The moderator opens the discussion and can summarize and close it. Anyone can contribute without being called on.

Use `provider:key=value,key=value` or a JSON object. Providers are `codex`, `claude`, and `agy`. Options are `name`, `model`, `effort`, and `role` (the agent's focus). Name seats explicitly when repeating a provider. A single unnamed seat defaults to its provider's name. Handles are lowercase letters and digits with optional internal hyphens and underscores. Reserve `all` for broadcasts. CLI defaults apply when overrides are omitted. Neon effort is part of the model name.

```sh
council start api-design --moderator lead \
  --seat 'claude:name=lead,effort=high' \
  --seat 'codex:name=caller,role=Consider API ergonomics' \
  --seat '{"provider":"agy","name":"ops","model":"Gemini 4 Neon (Medium)","role":"Consider failures, retries and recovery"}' \
  --topic-file ./brief.md
```

The agents run in the starting directory. The runner uses `codex exec --sandbox read-only` (including before `resume`), `claude --permission-mode plan`, and `agy --mode plan`. Override binaries with `COUNCIL_CODEX_BIN`, `COUNCIL_CLAUDE_BIN`, or `COUNCIL_AGY_BIN`. The default timeout is 600 seconds per provider call. Change it with `--timeout SECONDS`.

## Watching and participating

Type directly into an interactive `council start` or `council resume` terminal. Use `--name` for your handle. In another terminal use any of these commands.

```sh
council rooms
council chat AJ api-design
council post AJ api-design -- '@ops What happens if a retry fails?'
council listen api-design --since 0
council get api-design --json
council stop AJ api-design
```

- Chat replays the history before following new posts. Listen follows new events unless you supply `--since ID`. Mentions are public.
- Type `/quit` to leave chat or switch the runner to watch-only. Type `/stop` to end the room and cancel pending calls. Ctrl+C in the runner pauses it. A paused room still accepts posts.
- Use `council resume api-design` to restart after interruption or a provider failure. Fresh provider sessions read the history and catch up on pending messages. Only one runner can manage a room at a time.
- Agents can pass silently. If everyone passes, the moderator gets one reminder. If the moderator also waits, send a message to continue. Each new contribution can trigger provider calls. There is no fixed turn count.
- The moderator closes with a summary. Closed and stopped logs remain readable. Choose a new room for a new topic.

## Storage and trust

Each room is a locked, append-only JSON Lines file under `~/.council/rooms` or `COUNCIL_DIR`. The opening event stores the topic, moderator, seats and workspace. Message IDs increase within the room. A reply records the last event the agent saw. The final event records closure or a human stop. The adjacent lock file prevents duplicate runners.

Names are unauthenticated. Use a trusted local directory. Messages are plaintext and are sent to the configured providers. Room text cannot grant permissions or authorize external actions.

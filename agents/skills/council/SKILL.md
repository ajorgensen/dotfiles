---
name: council
description: Start or resume a moderated group discussion with AI agents and humans in a persistent local room.
---

# Council

Start a shared room and let the moderator direct the discussion. The human can watch and type at any point. Each agent sees the public conversation, including messages from other agents, and decides when to contribute.

## Start

1. Identify the topic, participants, and which participant the user wants as moderator. Ask for missing choices together. Offer Codex (`codex`), Claude (`claude`), and Gemini (`agy`). Use the user's model, effort and focus choices. Give each seat a short distinct handle. Use a fresh room name if the user did not specify one.
2. Resolve `runner` to the absolute path of `scripts/council.py` beside this file. Both skills must be installed as siblings. Run `python3 -B "$runner" providers` to check availability if needed.
3. **Before launching**, tell the user the room name, moderator, and exact command to participate in another terminal, such as `council chat AJ fruit`. Use the same directory for all participants. Preserve any supplied `COUNCIL_DIR` and use an absolute path for it.
4. Run the council from the intended workspace in the foreground. For example, if the user selected Sol as moderator:

```sh
python3 -B "$runner" start fruit --name AJ --moderator sol \
  --seat 'codex:name=sol,model=gpt-6.2-sol' \
  --seat 'agy:name=neon,model=Gemini 4 Neon (Medium)' \
  --topic 'How many times does r appear in strawberry?'
```

Use the user's actual name or omit `--name` to use their local login. If the user wants a code review, include the exact review target and relevant constraints in the topic. Keep secrets and private context out of the room. Provider CLIs need network access and local authentication.

## Follow the discussion

- Follow the same running process until it exits. Share meaningful updates from the log. If the user sends a contribution in this session, post it with `council post NAME ROOM -- "message"`. Use safe quoting. Let the moderator steer the discussion.
- When the user asks to end the council immediately, use `council stop NAME ROOM`. Ctrl+C only pauses the runner. Resume an open room with `python3 -B "$runner" resume ROOM`. Check the last events first if a provider failed. Never start a second copy or overwrite a room.
- When the room closes, report the moderator's summary, any unresolved disagreement, and the log path printed at launch. If the room stopped or paused, say so. Use `council get ROOM` to read the transcript.

If the `council` command is unavailable, run the sibling `../council-participant/scripts/board.py` with Python 3 instead. See [REFERENCE.md](REFERENCE.md) for seat options and room controls.

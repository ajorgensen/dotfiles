# Council Reference

## Seat specs

Pass one `--seat` flag per panelist to `council.py init` (minimum 2).

### Shorthand syntax

- Bare provider: `claude`, `codex`, `agy`
- Provider with options: `provider:key=value,key=value`
- Supported keys:
  - `model`: passed to the CLI model flag
  - `effort`: reasoning/thinking effort (omit for `agy` Neon models like `Gemini 4 Neon (High)`, where the model name includes the effort)
  - `role`: optional lens prepended to the panelist's prompts
  - `name`: optional custom seat label (`[a-z0-9][a-z0-9_-]*`); defaults to `<provider>` or `<provider>-1`, `<provider>-2` when repeated

### JSON syntax

Use a JSON object when a value contains commas or special characters:

```bash
--seat '{"provider":"agy","name":"gemini-high","model":"Gemini 4 Neon (High)","role":"Migration and lock-risk reviewer"}'
```

### Examples

Two-way schema review with explicit model and effort:

```bash
python3 <skill-dir>/scripts/council.py init \
  --cwd "$PWD" \
  --brief-file /tmp/schema-brief.md \
  --seat 'claude:model=claude-opus-5-5,effort=high' \
  --seat 'agy:name=gemini,model=Gemini 4 Neon (High)'
```

Three-way architecture panel:

```bash
python3 <skill-dir>/scripts/council.py init \
  --cwd "$PWD" \
  --brief-file /tmp/arch-brief.md \
  --seat claude \
  --seat codex \
  --seat agy:name=gemini
```

Same-provider adversarial split:

```bash
python3 <skill-dir>/scripts/council.py init \
  --cwd "$PWD" \
  --brief-file /tmp/api-brief.md \
  --seat 'claude:name=proposer,role=Design the simplest API that serves the caller' \
  --seat 'claude:name=skeptic,role=Find failure modes, lock risks, and migration hazards'
```

Single-round multi-model code review:

```bash
python3 <skill-dir>/scripts/council.py init \
  --mode review \
  --cwd "$PWD" \
  --brief-file /tmp/review-brief.md \
  --seat 'claude:effort=high' \
  --seat 'codex:effort=high'
```

## Turn contracts and statuses

### `debate` mode (default, `--max-rounds 3`)

Every panelist runs read-only and ends with a fixed status:

- `AGREE`: endorses the current converged proposal with no blocking objections.
- `CONDITIONAL`: agrees only if specific named changes are adopted.
- `DISAGREE`: holds a competing position backed by concrete failure modes or repo citations.
- `ESCALATE`: remaining trade-off depends on product priority or user preference, not technical merit.

`council.py round` reports `"consensus": true` only when `mode == "debate"`, `round >= 2`, every seat succeeded, and every seat ended with `STATUS: AGREE`.

### `review` mode (`--max-rounds 1`)

Every reviewer runs read-only, reports numbered `[BLOCKING]` / `[ADVISORY]` findings with `file:line`, failure mode, and minimal fix, and ends with:

- `APPROVE`: no blocking findings.
- `COMMENT`: advisory notes or questions only.
- `REQUEST_CHANGES`: one or more blocking defects or regressions.

Session IDs are still recorded on Round 1, so the Chair can run an optional Round 2 cross-check (`council.py round <run-dir> --note ...`) if reviewers contradict each other on a blocking issue.

## Optional lenses

Default to peer architects with no extra lens when mixing distinct providers. Add `role=` lenses when stress-testing a specific risk or running multiple seats of the same provider:

- **Schema & migrations:** `Data modeler (invariants and query ergonomics)` vs. `Migration skeptic (locking, backfills, rollback)`
- **API design:** `Caller advocate (minimal ergonomic surface)` vs. `Operations reviewer (failure modes, idempotency, compatibility)`
- **Security / reliability:** `Proposer` vs. `Red-teamer`

## Runner subcommands

| Command | Purpose |
| --- | --- |
| `council.py providers` | Show whether `claude`, `codex`, and `agy` binaries exist on `PATH` |
| `council.py init ...` | Create an ephemeral `/tmp/council/<slug>-<id>/` run and `state.json` |
| `council.py round <run-dir> [--note ...]` | Run the next round in parallel and print a JSON summary |
| `council.py retry <run-dir> [--seat <name>]` | Retry failed (or named) seats in the latest round using their saved prompt |
| `council.py status <run-dir>` | Print full `state.json` |
| `council.py transcript <run-dir>` | Write combined `<run-dir>/transcript.md` |

## Runtime notes

- All panelists run in read-only mode (`claude --permission-mode plan`, `codex exec --sandbox read-only` / `sandbox_mode="read-only"`, `agy --mode plan`).
- Nested CLI runs require outbound network access and CLI auth state. If your Chair session runs in a restricted terminal sandbox, approve unsandboxed execution for `council.py round`.
- Override binaries for custom wrappers or tests via `COUNCIL_CLAUDE_BIN`, `COUNCIL_CODEX_BIN`, and `COUNCIL_AGY_BIN`.

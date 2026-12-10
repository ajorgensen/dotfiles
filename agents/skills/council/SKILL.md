---
name: council
description: Use when the user asks to run a council or have multiple AI agents debate a design, schema, or trade-off, or independently review code changes.
---

# Council

The current session acts as the **Chair**. You frame the brief, run parallel read-only rounds through `scripts/council.py`, steer between rounds when needed, and synthesize the outcome. Do not participate as a panelist.

## Modes

- **`debate` (default, 3 rounds):** Multi-round design, schema, or architecture discussion converging toward consensus.
- **`review` (default, 1 round):** Independent blind code reviews from multiple agents, synthesized into deduplicated, code-verified findings. Run an optional Round 2 cross-check only if reviewers contradict each other on a blocking issue.

## Available panelists

| Panelist | Provider | Model override | Effort / thinking override |
| --- | --- | --- | --- |
| Claude | `claude` | `model=<name>` | `effort=low\|medium\|high\|xhigh\|max` |
| Codex | `codex` | `model=<name>` | `effort=low\|medium\|high\|xhigh` |
| Gemini | `agy` | `model=<name>` | `effort=low\|medium\|high\|xhigh\|max` (omit for Neon models) |

Each provider uses its CLI default model and effort unless overridden. For `agy` Neon models (such as `Gemini 4 Neon (Low)`, `Gemini 4 Neon (Medium)`, `Gemini 4 Neon (High)`), the model name includes the effort; omit `effort=`. Users can pick any 2+ seats, including multiple seats of the same provider with different models or lenses.

## Kickoff

1. If the user has not chosen panelists or a topic, show the available panelists and ask:
   - Which panelists (and how many seats) to include, plus any model, effort, or focus overrides.
   - The problem statement or review target (diff/PR/branch) if not already clear from chat.
2. If the user already specified panelists and a topic, pick `debate` or `review` from the request and start without extra confirmation.
3. Run `python3 <skill-dir>/scripts/council.py providers` if you need to confirm which CLIs are installed.

## Chair workflow

Resolve `<runner>` as `python3 <skill-dir>/scripts/council.py` (relative to this `SKILL.md`).

1. **Write the brief:** Create a short markdown brief in `/tmp/` with the goal, constraints, and relevant repo paths (or exact `git diff <base>...HEAD` command and spec for `review`). Do not paste large files; panelists inspect the workspace read-only.
2. **Initialize the run:**
   ```bash
   python3 <skill-dir>/scripts/council.py init \
     --mode debate \
     --cwd "$PWD" \
     --brief-file /tmp/council-brief.md \
     --seat claude:effort=high \
     --seat codex:effort=high
   ```
   Pass `--mode review` for single-round code reviews (override `--max-rounds` if requested). Save `run_dir` from the JSON output (ephemeral under `/tmp/council/`).
3. **Run Round 1 (blind):**
   ```bash
   python3 <skill-dir>/scripts/council.py round "$run_dir"
   ```
   If one seat fails, re-run only failed seats with `retry "$run_dir"` instead of redoing the round.
4. **Relay if multi-round:** Read every `round-N-<seat>.md` file. In `debate` mode (or when cross-checking a disputed blocking finding in `review` mode), run the next round with an optional steering `--note`:
   ```bash
   python3 <skill-dir>/scripts/council.py round "$run_dir" \
     --note "You agree on table layout; resolve the backfill lock risk in Round 2."
   ```
   Stop when `consensus` is `true`, when remaining disagreements are `ESCALATE` decisions for the user, or when `reached_max_rounds` is `true`. Never force fake agreement.
5. **Synthesize:** Run `python3 <skill-dir>/scripts/council.py transcript "$run_dir"` and report:
   - **`debate`:** Agreed design, resolved trade-offs (and rejected alternatives), open decisions for the user, and `<run_dir>/transcript.md`.
   - **`review`:** Verify claimed defects against the repo, deduplicate, and group into blocking vs. advisory findings (noting which reviewers flagged each), any disagreements between reviewers, and `<run_dir>/transcript.md`.

For seat spec syntax, turn contracts, and optional lenses, see [REFERENCE.md](REFERENCE.md).

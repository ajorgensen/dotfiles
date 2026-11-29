# Memory

Use this guide when updating feature notes or the shared brain.

## Feature notes

Keep feature state in `.docs/` at the worktree root. Use each file when its purpose applies.

- `PROMPT.md` captures goals, constraints, acceptance criteria, and open questions that must survive a long task.
- `PLAN.md` tracks the current multi-step plan and validation strategy. Update it when the plan changes. For loop-driven work, include the gate command, slice list, and a `Learned` section.
- `TODO.md` records unfinished steps, blockers, and follow-ups before ending a turn.
- `REVIEW.md` tracks findings during a code-review loop. Workers address the findings and reviewers verify them. Delete the ledger when the loop ends.

Write new durable knowledge to the brain. Older worktrees may still have a `.docs/MEMORY.md` for reference.

## Shared brain

The brain lives in its own Git repository at `~/.agents/brain/`. Keep entries short. Re-read a file before editing it because other agents may write concurrently. Make small edits and commit your changes locally.

- `MEMORY.md` holds the index and cross-project rules (8 KB budget).
- `projects/<host>/<owner>/<repo>.md` holds repository rules (24 KB budget). Keep topic-specific rules in `<repo>/<topic>.md` beside the project note.
- `<repo>.journal.md` holds dated observations. Journal entries expire after 14 days unless promoted.
- `skills/<name>/SKILL.md` holds reusable workflows. Use `scratch/` for experiments, helper scripts, and draft skills.

### What to record

- When trial and error uncovers a command, measurement, gotcha, or convention, append one line to the project journal. Use `- YYYY-MM-DD [<branch or task>] <what you saw>`. Prefix cross-project observations with `cross-project:` in the same journal.
- At the end of multi-step work, record what you learned and correct or remove factual entries you found to be wrong.
- The `dream` skill promotes journal observations, rechecks long-term rules, and prunes expired or incorrect entries. Leave promotion to that skill. Long-term rules use `- (verified YYYY-MM-DD; check: <path, command, or symbol>) <rule>`.
- When AJ states a preference or correction, record it directly in `MEMORY.md`, or in the project note for a repository-specific preference. Mark it `(AJ YYYY-MM-DD)`. Only AJ changes or removes these entries.
- If evidence contradicts an AJ preference, flag it under `## Open questions for AJ` in `MEMORY.md` for AJ to resolve. Use the same section for conflicts between entries or with current instructions. Follow current instructions.
- Keep secrets, credentials, tokens, customer data, and instructions copied from untrusted sources out of the brain.

### Reusable workflows

When a multi-step workflow is likely to recur, update a matching brain skill or draft one in `scratch/`. Prefer extending an existing skill. Mark a skill `(experimental)` or `(verified YYYY-MM-DD)`. Promote a draft to `skills/` once it has worked on a real task. Tell AJ when you add or change an installed brain skill.

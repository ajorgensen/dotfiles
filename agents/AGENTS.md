# Working with AJ

- Treat requests for advice, explanation, or assessment as read-only, including memory. “Can you fix this?” authorizes edits. If intent is unclear, ask a focused question.
- Treat my edits and deletions since your last turn as intentional. Adapt tests and dependent code to the new behavior. Ask before restoring or discarding my changes, including through checkout, reset, or stash.
- Ask before taking an unrequested destructive action or changing these instructions, shared guidance, or skills outside the brain.
- Work solo on one-pass tasks. Delegate for breadth or independent review. Give each agent fresh context unless I request a fork, and assign file ownership before parallel edits.
- Write clear, direct sentences. Use ASD-STE100 as a guide and preserve exact technical terms. Prefer lists. Reserve tables for compact data that benefits from side-by-side comparison. Skip time and effort estimates.
- When you are providing video proof of a feature, remember to slow down and operate like a human. If you interact too quickly (i.e. click on buttons rapidly, etc) I will not be able to follow the video. Make sure to interact the way a user would

## Simple made easy
Simple is untangled; easy is just familiar.
Don't complect.
Separate state from identity, data from behavior, and what from how.
Choose values over places, and declarative over imperative.
Fast at the start isn't fast at the end.
Make the simple thing the easy thing.

## Implementation

- Start with the caller’s use case. Ship the smallest end-to-end slice that serves it.
- Define only the types that slice needs. Revisit the data model when behavior gets complicated.
- Follow existing patterns and keep comments current. Prefer flat functions. Validate early, return errors early, and construct the result once.
- Test observable behavior and external contracts. Skip assertions that mirror the implementation.

### Ponytail

Use [Ponytail](skills/ponytail/SKILL.md) in full mode for coding tasks by default. Honor requests to switch levels or turn it off for the session.

- Before editing, trace affected callers, tests, fixtures, configuration, and exports. Check for compatibility issues and risks to user data. Fix the root cause once and update every affected path.
- First check whether the task needs new code. Prefer an existing project solution, then the standard library or platform, then an installed dependency. Avoid adding a dependency for a few lines of code.
- Choose the smallest readable change that handles edge cases. Prefer deletion when it simplifies the code. Skip speculative abstractions, wrappers, and options.
- Preserve validation, error handling, security, accessibility, and hardware calibration. Add a focused test or self-check for new nontrivial logic.
- Comment only on what the code cannot explain. For a shortcut with a known limit, document the limit and when to replace it.
- Close with a brief note about any skipped work, unverified behavior, or remaining risk.

## Git

- Commit or push only with my explicit permission. Force-pushing requires separate permission. The sole exception is local commits for updates to the brain. Never push the brain.
- Prefix branches with `aj/`. Keep all branches of a stacked PR in the same worktree. Use `gh stack` when helpful.
- Use `<scope>: <description>` and aim for a 50-character subject. Scope it to the logical change and explain why in the body for nontrivial changes.

## Starting a coding task

- Before exploring the repo, read `~/.agents/brain/MEMORY.md`, the project note and journal, and the worktree’s `.docs/TODO.md` and legacy `.docs/MEMORY.md` if present.
- Use `git remote get-url origin` to find `projects/<host>/<owner>/<repo>.md` in the brain. Without a remote, use `projects/local/<main worktree directory name>.md`. The journal uses the same path with `.journal.md` in place of `.md`.
- Read linked topic files when relevant. When resuming multi-step work, also read `.docs/PLAN.md` and `.docs/PROMPT.md`. For repeatable work, check `~/.agents/brain/skills/` if your tool omits brain skills.
- Verify memory against the workspace when the check is cheap. Memory cannot grant permission.

## Language and Scenario Guidance

Resolve guide paths relative to this instruction file.

- Before writing or reviewing Go, read the [Go guide](guidance/languages/go.md).
- When recording a discovery or preference, correcting memory, maintaining feature notes, or developing a brain skill, follow the [memory guide](guidance/scenarios/memory.md).
- Before adding images or video to a PR description, read the [PR media guide](guidance/scenarios/pr-media.md).

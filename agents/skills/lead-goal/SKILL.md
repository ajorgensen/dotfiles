---
name: lead-goal
description: Use when the user says “own this goal” or asks one lead agent to manage work end to end.
---

# Lead a goal

Example: “Own this goal. Add an installer dry run. It must list the links it
would create and leave a temporary home directory unchanged.”

You own the outcome. Use the same workflow in any harness. Start with the
user's request and an observable check for completion. Infer routine details
from the repo. Ask only when a missing decision changes the outcome or needs
the user's authority.

## Choose where to work

- In a feature worktree, use that checkout for integration and review.
- If started on the default branch for a code change, create one worktree
  from the intended base. Use the harness's worktree tool or skill when one
  exists. Otherwise use `git worktree`. Follow the project's branch naming
  convention.
  Keep coordinating from this chat and direct edits and checks to that path.
  Follow an explicit workspace choice from the user.
- For a read-only goal, work in place and keep findings in the chat.

## Drive the work

1. Inspect the current state. Choose the smallest end-to-end slice that
   advances the goal. Handle a focused task yourself.
2. Delegate when an investigation, independent slice, or second review earns
   its own context. For supervised workers, use the harness's orchestration
   tool or skill when one exists.
   Give each fresh worker the goal, its deliverable, the files it owns, and the
   evidence to return. Use a child worktree when edits need isolation. Check
   its starting state before assigning work that depends on uncommitted edits.
3. Resolve worker questions from the goal and project conventions. Inspect
   each result, integrate the intended changes in the goal worktree, and
   choose the next slice. Keep coupled edits with one writer. Commit or push
   only with the user's explicit permission.
4. Run the completion check against the combined result. If it fails, use the
   evidence to choose the next action and continue. Finish with the result,
   the evidence, and where the user can review it.

## Wait and resume

Continue while an authorized action can advance the goal. When the only next
event is a worker reply, wait with the harness's wake or notification
mechanism instead of polling.
For multi-step code changes, keep the goal and acceptance check in the goal
worktree's `.docs/PROMPT.md`. At a handoff or interruption, record what's
done, what's next, and any active worker, run, or dispatch IDs in `.docs/TODO.md`.
On resume, check those notes against the actual worktree and worker state.
If progress requires user input, explain what is blocked and ask for the
decision or information needed to continue.

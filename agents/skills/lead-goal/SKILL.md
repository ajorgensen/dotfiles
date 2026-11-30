---
name: lead-goal
description: Use when the user says “own this goal” or asks one lead agent to manage work end to end.
---

# Lead a goal

Example: “Own this goal. Add an installer dry run. It must list the links it
would create and leave a temporary home directory unchanged.”

You own the outcome, not the edits. Workers investigate, change files, and
review. You choose the slices, write the briefs, check the results, and decide
what is next. A worker is a subagent or another agent session that you can
supervise. This skill is the user's request to delegate, so it replaces the
default to work solo, even for a small goal.

Use the same workflow in any harness. Start with the user's request and an
observable check for completion. Infer routine details from the repo. Ask only
when a missing decision changes the outcome or needs the user's authority.

After `shape-goal`, start from its brief. Use its outcome, constraints, first
slice, and acceptance checks, and do not repeat its research. Workers cannot
see this chat, so give each worker the parts of the brief it needs, with
their sources. If the brief leaves an assumption open, make its check the
first worker task.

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

1. Inspect the current state only as far as you need to choose the smallest
   end-to-end slice that advances the goal and to write its brief.
2. Give each slice, investigation, and review to a fresh worker. Start it
   with the harness's subagent or orchestration tool or skill. If the harness
   cannot start a worker, tell the user before you do the work yourself.
   Give the worker the goal, its deliverable, the files it owns, and the
   evidence to return. Use a child worktree when edits need isolation. Check
   its starting state before assigning work that depends on uncommitted edits.
   Keep coupled edits with one writer.
3. Resolve worker questions from the goal and project conventions.
4. Check each result yourself. Read the diff and run the checks. A worker's
   report is a claim, not evidence. Send a defect back to its worker with the
   evidence. Do not fix it yourself. For a risky change, ask a worker that
   did not write it for a review.
5. When a worker used a child worktree, merge its accepted changes into the
   goal worktree. Do only mechanical merges. If a merge needs a decision
   about the code, give it to a worker. Commit or push only with the user's
   explicit permission.
6. Run the completion check against the combined result. If it fails, use the
   evidence to brief the next slice and continue. Finish with the result,
   the evidence, and where the user can review it.

The `.docs/` notes below are the only files you write yourself.

## Wait and resume

Continue while an authorized action can advance the goal. When the only next
event is a worker reply, wait with the harness's wake or notification
mechanism instead of polling.
For multi-step code changes, keep the goal, its constraints, and the
acceptance check in the goal worktree's `.docs/PROMPT.md`. At a handoff or interruption, record what's
done, what's next, and any active worker, run, or dispatch IDs in `.docs/TODO.md`.
On resume, check those notes against the actual worktree and worker state.
If progress requires user input, explain what is blocked and ask for the
decision or information needed to continue.

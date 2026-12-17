---
name: catch-up
description: Use when the user says "catch up" or "catch me up" to resume an old thread and decide whether the work still matters.
---

# Catch Up

Give the user a short, read-only assessment. Leave files, memory, Git refs,
GitHub, running resources, and thread state unchanged.

## Check whether the work is still needed

Read the thread to identify the original goal, branch, PRs, and issues.
Inspect the working tree and local history. Use read-only GitHub queries
to check the current default branch, PR base, CI, reviews, and related work.
If live state is unavailable, say what you could verify and what remains unknown.

- Was the PR merged or closed? Does the original problem still exist?
- Did another change fix it or make it obsolete?
- Is a teammate further along on the same problem?
- Does the remaining benefit justify more work?

Recommend **Drop** only when the evidence is clear. Otherwise recommend **Continue**.

## Drop

Explain why the work is obsolete and link the change or PR that supersedes it.
Identify any open PRs, issues, watches, or task-owned resources that need
attention. If a teammate's open PR takes over, keep the shared issue open
and suggest a handoff.

## Continue

Check for changed APIs, invariants, and moved or deleted paths since the
branch diverged. A clean merge can still break the design. If the approach
no longer fits, describe the smallest change that would make it work.

## Summarize

Keep the answer short enough to scan in 15 seconds. Skip the commit log.

- **What this is** — Explain the problem and why it matters in one sentence.
- **Where it stands** — Link the PR or issue. Cover what's built, how it fits
  the current base, and the latest CI and review state.
- **What's left** — List up to three blockers, remaining changes, or cleanup items.
- **Next step** — Lead with Drop or Continue and give one concrete action or decision.

## Follow-up actions

Only act on a separate explicit request. Apply the user's Git and permission
rules to each action. Force-pushing requires separate permission.

- For approved cleanup, close only this thread's obsolete PRs or issues.
  Never merge or close a teammate's PR. Get approval before posting a handoff.
  Identify task-owned resources by recorded handle and verify ownership
  before stopping them. Preserve shared data and user edits.
- For an approved rebase, preserve uncommitted work, record the original head,
  compare the result with `git range-diff`, and run focused checks. If a
  force-push is separately authorized, use `--force-with-lease` with the
  verified pre-rebase remote head.

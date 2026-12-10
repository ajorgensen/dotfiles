---
name: orchestrate
description: Use when the user says "orchestrate this goal"
---

# Planning

1. Inspect the workspace and relevant context before making changes. Do quick checks yourself. When parallel research helps, give lightweight subagents focused, read-only tasks and ask for findings with sources.
2. Combine the findings to establish the goal, constraints, deliverable, and observable success criteria. Decide how to verify each criterion. If a material ambiguity or a decision the user should own remains, ask focused questions. Explain the options and tradeoffs when useful, and wait before doing work that depends on the answer.
3. Keep the plan proportional to the goal. Handle simple tasks directly. For larger goals, split the work into end-to-end slices with clear ownership.

# Implementation

1. Delegate bounded slices to lightweight subagents when it helps. Give each agent the relevant context, its file ownership, and the behavior it must verify. For routine delegation, prefer a faster configured model from the same provider if suitable; otherwise inherit the parent model. Set thinking to `low` explicitly.
2. Implement each slice outside in. Start at the system boundary the caller uses, define the observable behavior there, and work inward only as far as needed.
3. Use a red–green–refactor loop. Show the gap with a failing check or reproducible example. Make the smallest change that delivers the behavior and rerun the check. Refactor the implementation and affected tests for clarity, then verify again. This is not a TDD requirement: reuse existing checks or manual reproduction when they suffice, and add tests only when they provide lasting value.
4. Review the integrated change for correctness, regressions, and whether the tests check observable behavior. Use an independent reviewer when the scope or risk warrants it. Fix actionable findings and recheck the affected behavior.

# Final

1. Run the final checks against the integrated result. Gather direct, reproducible evidence for each success criterion at the boundary the caller uses. A subagent's report or a passing lower-level test is not proof that the end-to-end behavior works.
2. If a check fails or the evidence does not demonstrate the criterion, return to Implementation to fix the problem, then rerun the affected checks. If a blocker prevents verification, do not claim the criterion is met.
3. Report the result with the evidence for each criterion, such as the exact command and observed result. State what remains unmet or unverified and why.

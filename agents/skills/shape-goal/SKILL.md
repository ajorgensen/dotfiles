---
name: shape-goal
description: Use when the user says “shape this goal” or wants to turn a rough idea into a researched implementation plan.
---

# Shape a goal

Start with a concrete use case. Who needs to do what, and what would they
observe if it worked?

## Investigate and refine

1. Trace the use case through the current system. Inspect the entry point,
   existing behavior, and any tests or prior decisions that constrain the change.
2. Check the assumptions that could change the approach. For example, before
   planning around an API feature, check the installed version and its upstream
   documentation. Use a small read-only check when it can settle a question.
   If evidence rules out an approach, revise the plan.
3. Ask the user one question at a time when a choice changes the outcome,
   scope, or acceptance check. Give a recommendation and explain the tradeoff.
   Use each answer to guide any further research.

## Deliver the brief

State the outcome and constraints, the smallest useful end-to-end slice,
and how to verify the requested behavior. Point to the files, command results,
or primary sources that support consequential decisions. If a material
assumption is still open, say how to check it and what depends on the answer.

“Shape this goal” ends with the brief in chat. For “shape this goal, then own
it,” continue with the `lead-goal` skill using the brief and its acceptance
checks. If the user asks to review the plan first, wait for their decision.

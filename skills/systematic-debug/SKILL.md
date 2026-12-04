---
name: systematic-debug
description: Scientific root-cause debugging workflow with anti-loop protection and automatic escalation to reasoner on stalled bugs.
---

# Systematic Debugging Superpower

Never apply speculative fixes. Follow this strict diagnostic loop:

## Step 1: Reproduce Deterministically
1. Isolate the bug into the smallest possible failing command or single unit test.
2. Capture the exact error message, stack trace, and environment state (OS, shell, runtime version).

## Step 2: Trace Data & State Flow
1. Use `explorer` if the call path spans >5 files.
2. Formulate **one** falsifiable hypothesis explaining the root cause.

## Step 3: Surgical Verification
1. Apply a minimal fix targeting only the root cause.
2. Re-run the exact reproduction test/command.

## Step 4: Hard Escalation Rule
- If **2 consecutive fix attempts fail**, STOP editing immediately.
- Invoke `reasoner` (`gpt-6.2-astra`) passing:
  1. Exact error output and reproduction command.
  2. Diff/summary of the 2 failed attempts.
  3. Hypotheses already ruled-out.
- Apply `reasoner`'s deterministic fix plan, verify with the reproduction test, and run `reviewer` on the final diff.

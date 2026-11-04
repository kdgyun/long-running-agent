# Evidence-driven deep review

Use for a requested in-depth code/design review, or when selected in the project profile. This procedure is independent of language, host agent, repository service and knowledge-base tooling. Existing task scope, project instructions and permissions remain authoritative.

## Establish the contract and version

Read the actual request, design/RFC, acceptance criteria and relevant existing decisions. Identify the behavior being changed, the behavior that must remain unchanged, and the observable outcome. Mark ambiguous requirements as questions rather than inventing product policy.

Identify the actual review target and baseline. For a PR, record base/head commit IDs and any local changes; the default branch is not automatically the PR implementation. Recheck the target before posting findings. Distinguish introduced defects, pre-existing defects, design questions and optional improvements.

Keep the evidence layers separate: a ticket's status is a record, a commit is code evidence, and an observation/test concerns a particular runtime and source state. One does not prove the others. Check versions before combining them.

## Trace the behavior beyond changed lines

For each meaningful changed behavior, trace the applicable chain from entry/caller through validation and authorization, transformation, state change, persistence, output/event, and downstream reader/consumer. Follow failures and recovery as well as successful returns. Inspect surrounding code and tests where the diff alone cannot establish the behavior.

Classify discovered dependencies as affected, relevant-but-unchanged, false match, or unresolved. A same-name search hit is only a candidate; an untouched caller does not automatically require a change. Use actual call/value flow, types and contracts to resolve it. Check alternate entry points and shared helpers when they can bypass the same rule.

Inventory the exposed operations, states and important invariants before choosing cases. Include what must **not** change. Extend the inventory when the actual code reveals another path; do not treat a generic checklist as a ceiling or claim exhaustive coverage from a bounded search.

## Form concrete failure hypotheses

Derive cases from the actual flow. Applicable prompts include:

- Boundary values and distinct meanings of omitted, null, empty, zero, default and invalid input.
- Allowed/forbidden state transitions, cancellation, reversal and repeated operations.
- Different roles, ownership boundaries and alternate entry points that may bypass a guard.
- Duplicate delivery, retry, concurrent work, stale reads, ordering, lost updates and partial completion.
- Transaction boundaries and external effects: which results survive an exception, rollback or timeout?
- Persisted representation and readback: do later consumers interpret the same value or state correctly?
- Compatibility of API/event/schema/configuration changes with current producers, consumers and rollout order.
- Resource, query and throughput behavior where the actual access pattern or stated workload makes it material.

Turn a suspicion into a specific input/state and causal path: **trigger → executed path → incorrect effect → affected consumer or invariant**. Explain its significance using realistic preconditions. Do not inflate severity from an unsupported worst case or assert a performance problem from code style alone.

## Try to disprove each important suspicion

Before promoting a candidate, look for the control that would make it impossible: upstream validation, framework behavior, database constraints, transaction scope, locks, idempotency handling, caller guarantees, a different concrete implementation, or existing tests. Verify that the control covers the alleged entry and failure path rather than merely existing somewhere in the repository.

Record disconfirming evidence and dismiss candidates when it defeats the causal chain. Separate a requirement gap from an implementation defect. A known framework or library behavior that is uncertain should be checked against its actual version and authoritative documentation or a small local experiment.

Retrieved snippets, static/lexical analysis, peer suggestions and test-discovery tools provide leads. Open the relevant complete source before making a claim. Truncated results, unsupported files, an empty search and a tool's clean summary do not establish absence, correctness or complete coverage. Agreement between agents reading the same source is not independent runtime verification.

## Verify the consequential hypotheses

Use the smallest meaningful evidence that resolves the uncertainty. A clear static control/data-flow proof can support a finding; do not pretend it was dynamically reproduced. When execution is useful and permitted, use a focused existing test or isolated fixture and record the source state, command, exit status and observed behavior.

For a suspected regression, compare with the baseline when it can distinguish an introduced change from an existing defect. A dependency-install or compiler/setup failure is not reproduction of a behavioral bug. If a fix is also requested, the relevant regression should fail for the intended behavioral reason before the fix and pass afterward; preserve an unaffected path where relevant.

Respect review-only scope: do not silently fix the original implementation or provision shared/live data. Use an isolated scratch area for experiments when needed. Follow the project's actual verification requirements and the user's execution limits. Broaden checks when the evidence or a newly found dependency warrants it, not after every sentence or small edit.

Record each check honestly as a static trace, executed result, not executed, or unresolved. Keep environment limitations explicit and continue other useful review work rather than treating every unavailable test as a universal blocker.

## Independent review, when enabled

For a requested multi-ring review, [multi-ring-review.md](multi-ring-review.md) adds staged requests, candidate challenge, final verification and bounded resume support. These shared evidence rules still apply. A single-agent pass remains valid when independent peers are not appropriate or available.

Give a peer a bounded role with an independent question, such as contract/state invariants, downstream compatibility, or failure/recovery paths. Choose roles based on the change; do not require a fixed number of agents. Include version references and expected evidence, and define ownership so shared notes are not edited concurrently.

Have the peer form its own causal trace before giving it your conclusions when possible. The coordinator rechecks every proposed finding, resolves counterevidence, merges duplicates and records disagreements that remain unresolved. Neither a peer invocation nor majority agreement establishes that the code is correct.

## Keep an evidence ledger and a useful handoff

For a substantial review, keep concise evidence notes at the profile's `notes_file` or reuse an existing project artifact. [review-notes.md](../assets/review-notes.md) is an optional starting format, not a required report structure. Record:

- Scope, requirement sources and baseline/target versions.
- Important behavior/dependency paths and what was inspected or remains unresolved.
- Candidate failure conditions, supporting and disconfirming evidence, verification method and disposition.
- Findings ready for delivery, open design questions, actual checks and remaining coverage gaps.

Link the notes from a normal toolkit checkpoint with `--artifact`, keeping the handoff short. Preserve why a candidate was dismissed so another session does not repeat the same investigation. Notes are operational evidence, not the agent's private reasoning or a substitute for native session transcripts.

## Deliver and decide when to finish

Present confirmed, actionable findings with the exact target file/line, triggering conditions, impact, concrete evidence and a focused improvement direction. Use the project's priority convention if it has one. Keep design questions and optional suggestions distinguishable from defects. Do not add findings to satisfy a quota.

Continue through the other material in-scope paths after the first finding. Finish when the agreed scope has been reviewed, consequential hypotheses have been resolved or clearly carried as limitations, and findings have been checked for counterevidence and duplicates. Report specific unreviewed/high-risk paths when access, time or source completeness prevents coverage. Do not promise zero bugs or call a generic checklist “fully verified.”

For QA use, translate these principles to the project's actual observation surfaces and fixture rules. Browser automation, live data mutation, specific ticket systems and original-log submission are project choices rather than shared prerequisites.

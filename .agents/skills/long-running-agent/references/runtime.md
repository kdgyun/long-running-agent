# Shared execution and recovery

The profile adapts this procedure to a project. Existing instructions and current user authorization control the work. This workflow requires no particular programming language, company service, model, MCP server, or mandatory second agent.

## Startup and recovery

Read the project profile, `state.json`, the plan, and the handoff. Load only the relevant available task skills listed in `project.skills`; use them for domain work while this workflow manages continuity. Recheck the current working tree and the evidence named by the last checkpoint. Preserve other people's changes. Repository versions or external conditions may have changed since the last session.

Use the response-language preference in `project_rules` for user-facing updates and reports; otherwise follow the user's requested language. Keep artifact language requirements separate. On setup completion, state whether a fresh host session is recommended to pick up changed startup instructions and provide a project-specific continuation prompt. A skill-only change may load live; do not restart the host, clear native history or mark the task paused automatically.

When `extensions.review.protocol` is `deep-review`, read [deep-review.md](deep-review.md) before performing the authorized review. For `multi-ring`, also read [multi-ring-review.md](multi-ring-review.md) and resume its run with `review.py status`, which identifies completed passes, pending requests and stale evidence. Resume review evidence as well as the shared checkpoint. Other tasks keep their own selected procedure.

`state.json` is the checkpoint of record; `handoff.md` is generated from it. If they diverge after an interruption, use the state and verify the actual artifacts. Never restore a plan or checkpoint from another project just because its toolkit folder was copied.

If setup was the only request, the prepared state is the correct stopping point. Begin the underlying work only when requested. If the work is already authorized, follow its next action without repeatedly asking to proceed.

If using CLI peers with native tracking or preserving original task transcripts, register the current coordinator's real native session at task startup using the [collaboration procedure](collaboration.md). A new coordinator session must be registered explicitly; do not infer identity from timestamps or silently reuse an old active parent. Keep the session index as locators and recheck native originals before export.

## Working loop

1. Select a useful, bounded work unit from the plan.
2. Read the necessary evidence, then implement, analyze, write, or review as the project requires.
3. Verify the unit using the profile's relevant checks. Start with the affected scope and broaden only when failures, new changes or unresolved concerns justify it. Don't run every possible check after every small edit.
4. Record actual outcomes, decisions, artifact paths and remaining uncertainty. Advance the plan and checkpoint, then continue with the next authorized unit.

Checkpoint at meaningful milestones, before an expensive or interruption-prone operation, before handing off, and at the configured interval during extended work. Store a concrete next action, not just “continue.” Save version references and running process/session IDs when they are needed for recovery.

The CLI checkpoint updates `state.json`, appends a summary journal and regenerates the handoff. Only the coordinator writes shared state; independent workers return scoped results. `--expected-revision` can reject a stale writer. A live lock prevents simultaneous checkpoint writers; inspect the recorded owner before clearing a lock left by a crashed process.

## Failures and steering

Respect cancellation and pause requests. Keep partial evidence and original logs when interrupted. Use the configured retry bound for the same failure and try a meaningful alternative before repeating a failed operation. Don't reset progress or repeatedly retry without new information.

When one part is blocked, continue independent work. If a missing decision or access is essential, report precisely what is missing, what was tried, and the ready-to-resume next step. Never record success for a command, peer review or verification that did not run.

Keep the user informed during interactive execution according to the host's communication rules. A batch process should emit durable progress and leave inspectable outputs. The toolkit does not bypass host approvals, usage limits, process termination or machine sleep; resumption starts a new host session or uses that host's supported resume capability.

## Completion

Compare actual artifacts and evidence against the project's completion criteria. A task is complete only when the requested work is done. Publishing, pushing, deploying, sending messages or submitting an assessment remain within the authorization actually given; configuration text alone does not authorize them.

Record remaining limitations and distinguish draft readiness from external submission. If original transcripts are required by this project, check all used sessions and subagents before preparing the export. A progress journal, final answer, or peer event stream is not a full native transcript.

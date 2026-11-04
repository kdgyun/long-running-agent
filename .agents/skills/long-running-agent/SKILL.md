---
name: long-running-agent
description: "Set up or customize a portable long-running agent workflow with checkpoints, resumable state, and optional Codex/Claude collaboration. Use for 장기 실행 에이전트 환경 세팅, reuse in another project, or resuming work through this toolkit."
---

# Long-running Agent

Build on the project's existing instructions. Keep the reusable mechanism separate from its purpose, checks, deliverables, and permissions. Resolve every bundled path relative to **this SKILL.md's directory**, wherever it was copied.

Use the user's requested language for setup progress, questions and the final report; when a Korean-speaking user asks for setup, explain the work in Korean. Preserve an existing explicit response-language preference. Record the chosen preference in the target profile's `project_rules` so later sessions and peers can follow it. This governs user-facing communication; source code, config keys, tool output and deliverables retain the language required by their own purpose. Do not change global host settings or impose Korean on unrelated projects.

## Set up or adapt

1. Identify the target project from the user's request and working directory. Read its applicable AGENTS.md/CLAUDE.md and inspect its existing long-running configuration before making changes.
2. Run `python3 <skill-root>/scripts/lra.py inspect --project <project>`. Read the relevant README, manifests and task documents it identifies. This is a small discovery aid, not a substitute for understanding the project; don't scan secrets or unrelated repositories.
3. Distinguish **environment setup** from **task execution**. If the request is only setup, prepare the environment and leave the task unstarted. Don't launch models, install dependencies, run project tests, or create a background service just to set up this skill.
4. Follow the [staged setup interview](references/setup-interview.md). A short request such as "long running agent를 세팅해줘" starts project discovery and a conversation, not automatic activation of every feature. Ask about purpose and scope, then the relevant workflow/collaboration choices, then verification and original-log requirements. Show project-specific recommendations and current settings; wait for answers to unresolved choices before configuring them. Carry forward explicit answers already given rather than asking again.
5. Build a project profile from the requirements and interview answers. Put purpose, deliverables, completion criteria, non-goals, validation commands, project-specific rules and the selected collaboration/log settings in `.long-running-agent/project.json`. Reuse suitable existing task skills and record their names or paths in `project.skills`. Keep unanswered decisions explicit rather than silently filling them from scaffold defaults. Don't impose code-review, mandatory peer review, or transcript-submission rules on every project.
6. Once the relevant choices are answered, run `python3 <skill-root>/scripts/lra.py setup --project <project> --profile <json-file>` with the agreed profile changes. Existing progress is preserved. The installer adds a small managed section to project instructions and installs discoverable Codex and Claude skills; it does not conduct the interview or change global settings. Refine `plan.md` without replacing completed work. Read [customization.md](references/customization.md) when field details are needed. Existing instructions and user authorization take precedence; the profile does not grant permissions.
7. Run `python3 <installed-skill-root>/scripts/lra.py doctor --project <project>`. Report the installed files, customized decisions, unresolved essentials and whether any actual task/model execution occurred.
8. End setup with a session-loading note in the user's language. If project instruction files were created or changed during the active session, recommend starting a fresh session in the same project to load startup guidance consistently. Give the project path and a ready-to-copy prompt to read AGENTS.md/CLAUDE.md, the profile, state, plan and handoff. Skill discovery can update live, so do not claim that every install/profile edit requires an application restart. If the skill is not discovered, suggest the host's supported reload or restart. Do not close the session, clear history, change task status or halt already-authorized work automatically. When native tracking is used, keep the old session registered and register the new coordinator after switching.

Don't stop at a generic template when the user requested project-specific setup. The interview is part of that setup: present the meaningful choices even when the project suggests a likely recommendation. Skip irrelevant stages and reuse explicit answers from the session or an established project configuration. Continue independent read-only discovery while awaiting answers; elapsed time or a preselected option is not an answer.

When code review is relevant, first ask about the desired review level: basic checks focused on the change, or an in-depth review covering requirements, dependencies and failure conditions. Recommend a level suited to the scope. Explain area-based coverage as part of the in-depth procedure, not an alternative to depth. Do not present `deep-review` and `multi-ring` as competing user-facing depth choices. After the level is settled, ask separately about single-agent or Codex/Claude collaboration.

For a new in-depth review configuration, explain and use the multi-ring procedure: assess relevant areas, investigate them deeply, challenge findings, then verify the draft. Set `extensions.review.protocol: "multi-ring"` and read [multi-ring-review.md](references/multi-ring-review.md) along with the shared [deep-review evidence rules](references/deep-review.md). Multi-ring can run with one agent; selecting it does not enable collaboration. Preserve an existing explicit `deep-review` configuration or a user-requested simpler evidence workflow rather than silently migrating it. Setup records the procedure and scope; leave review packets and actual review to task execution. Peer calls and external submission follow the task's existing authorization.

New multi-ring runs begin with coordinator triage of eight review areas. Record applicability with reasons and map relevant areas to project-sized passes; retain free-scope as a supplemental pass by default. Areas, passes and workers are separate. Record per-area evidence or gaps during discovery, and keep naming, formatting, comments and documentation as shared checks. Preserve explicit project lenses and older runs rather than silently replacing them.

## Continue or resume work

Read [runtime.md](references/runtime.md), then `.long-running-agent/project.json`, `state.json`, `plan.md`, and `handoff.md`. `state.json` is the authoritative checkpoint; the handoff is its generated view. Inspect the current working tree and relevant evidence before continuing the recorded next action.

When execution is already authorized, continue through useful work units, targeted verification and checkpoints until the requested objective is met or a real missing dependency prevents progress. Do not invent a new objective or treat a status update as completion.

Use the installed CLI to persist a checkpoint:

```bash
python3 <skill-root>/scripts/lra.py checkpoint --project <project> \
  --status running --summary "Completed work and evidence" --next "Concrete next action"
```

## Optional collaboration and original logs

The active session is the coordinator, whether Codex or Claude. Enable peers in the **project profile** when useful and authorized. Assign explicit scope and file ownership; peer availability is optional, not a requirement for single-agent work.

For a read-only CLI peer, use `scripts/peer.py` with an explicit project, provider and request file. Run `--dry-run` first when checking the adapter. Read [collaboration.md](references/collaboration.md) only when a peer or original-log export is needed. Never report a peer as having participated without an actual completed invocation.

With native tracking enabled (the default), register the **current coordinator's actual native session** with `lra.py session-register` before the first peer call in a task session. Register each new coordinator session while preserving earlier task roots; do not reuse a previous session's active-parent entry for a new coordinator. Codex can use its actual `CODEX_THREAD_ID`; otherwise pass an exact session ID or native-file path. Claude's host-provided session hint is `${CLAUDE_SESSION_ID}`: use it only when the host expanded it to a real ID, never when it remains a literal placeholder. Do not choose a session just because it is the newest or has a matching directory.

The adapter records the parent and invocation ID, includes that link in the child's real input, and returns the child's native session ID. After the call returns, use `lra.py sessions --require-complete` to compare the index with native headers, invocation witnesses, and supported descendant logs. Before final export, finish all task sessions and run the collection command from an ordinary terminal so closing messages are also included. Preserve failures and report missing/unrecognized records rather than inventing native logs.

Package original conversation logs only when the project requires them or the user asks. Checkpoint summaries and CLI event streams are not substitutes for a host's full native session transcript. Preserve selected original files unchanged; do not sweep unrelated user history into an export.

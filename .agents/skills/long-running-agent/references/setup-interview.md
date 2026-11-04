# Staged setup interview

Use this procedure for agent-led setup or reconfiguration, including a bare request such as "long running agent를 세팅해줘". First inspect the target project, then help the user choose a configuration in small stages. The shell installer stays non-interactive; the agent conducts this conversation before passing agreed settings to it.

## How to ask

- Briefly explain what the project appears to need, citing relevant local instructions or task documents. Separate documented requirements, existing settings, and your recommendations.
- Ask only the current stage's unanswered questions, normally one or two and no more than three at once. Use the host's question tool when available; otherwise ask and yield for a reply. Do not depend on a particular host tool.
- Offer short choices with a project-specific recommendation and their practical effects. Free-text answers are valid. The user can answer several stages at once or explicitly delegate a choice to you.
- Wait for an answer before dependent configuration. Silence, a timeout or a preselected option does not select anything. While waiting, continue only independent read-only discovery.
- Reuse explicit choices and authorization from the current session. During an upgrade, show the existing configuration and ask about requested changes rather than restarting the interview. Scaffold defaults are not evidence of a prior user decision.
- Explain unfamiliar terms instead of asking the user to edit JSON or name a protocol. Skip questions that do not fit the actual task. Do not turn each implementation detail or preserved setting into another confirmation.

## 1. Purpose and scope

Summarize the apparent objective and the current setup/progress. Establish the deliverable, completion criteria and boundaries before choosing tooling.

Ask about unresolved choices such as:

- Is this implementation, code/design review, research, or another task? If the objective is already explicit, carry it forward.
- Which PR, version range, feature or source material is in scope?
- Should the work produce a local draft, modify source, or prepare a submission? Preserve any existing draft-review or publication boundary.

Map the result to `purpose`, `project.context_files`, relevant `project.skills` and project rules. Record a deadline only when supplied or documented. Setup alone leaves the underlying task unstarted; don't ask the user to reauthorize setup just to discuss its intended task.

## 2. Workflow and collaboration

Present the choices relevant to the agreed purpose. For code review, first settle the review level, explain the corresponding procedure, and then ask separately about workers.

Offer review levels in terms of the work the user needs:

| Level | Work |
|---|---|
| Basic review | Focus on the requested change, requirement alignment and evident defects using the project's normal workflow |
| In-depth review | Trace dependencies, failure conditions and counterevidence across relevant areas, then challenge findings and verify the draft |

Recommend a level appropriate to the actual scope. For a new in-depth configuration, explain that the multi-ring procedure implements that level: assess the eight subject areas, group the relevant ones into passes, investigate them deeply, then perform challenge and final verification. Area-based coverage describes what is examined; depth describes how thoroughly it is examined. Do not ask the user to choose "area-based versus in-depth" or "deep-review versus multi-ring". The protocol name is an implementation detail, not a third depth level.

Map the new in-depth choice to `extensions.review.protocol: "multi-ring"`; a new basic review leaves the bundled protocol unselected. Preserve an existing explicit `deep-review` selection or a requested simpler evidence workflow, and explain the current behavior when reconfiguring it. Do not silently migrate settings or existing runs.

Once the review level is settled, ask about worker choice: the active agent alone, or Codex/Claude collaboration with explicit peer roles. Multi-ring does not require eight agents, several models or a fixed finding count; an agent can perform all passes alone. For unrelated work, use its own available task skill and do not force a review choice.

Check executable availability without launching a model. State when authentication or actual invocation remains untested. Configure `collaboration.enabled`, `peers` and `ownership` from the answer; the current session remains coordinator. A selected collaboration mode prepares later calls, not a permission to call a peer during setup. If a selected CLI is missing, report it and ask whether to prepare it for later or proceed alone; don't silently install it or drop the choice.

Agree on meaningful limits when material, such as small checks versus a broader validation effort or a cap on review rounds/parallel peers. Ordinary checkpoint and retry defaults can be explained together; do not ask separately about every numeric field.

## 3. Verification and original logs

Present checks derived from the project's actual commands and the agreed scope. Ask about consequential uncertainty, such as permission to run local services or load tests during the later task. Do not run project tests, install dependencies or start services during setup.

Discuss original logs as a separate choice:

- Native session tracking is on in the scaffold. Explain that it links actual coordinator/child transcripts; it is separate from submitting them.
- Ask whether original conversations are part of the deliverable when the request and task documents leave this open. If submission is required by a document, show that requirement and resolve only remaining details; do not offer omitting it as a compliant alternative.
- Record the agreed `logging.keep_native_sessions` and `logging.submission_required` settings. Required submission keeps tracking enabled. Configure only task-specific session roots/files, not unrelated account history.
- Clarify any unresolved destination or pre-submission review boundary. Preparing a ZIP is distinct from publishing or uploading it. Preserve the user's existing authorization.

For required original logs, explain that new coordinator sessions must be registered, including the setup session if the assignment includes setup conversations. Registration needs a real native ID/path; leave missing identity explicit rather than guessing. Final collection happens after the task sessions finish, from an ordinary terminal.

Record validation in `execution.verification`, selected communication language in `project_rules` and submission metadata in `extensions` when useful. Preserve existing unrelated rules, paths and history.

## Apply and finish

Once the relevant answers are available, show a compact configuration summary and apply them. Do not add another approval round when the user has already chosen those settings. If a new conflict materially changes a choice, ask only about that conflict.

Merge the agreed profile, preserve the existing state/plan and run `doctor`. For a new project the task remains `prepared`; an existing task keeps its current status. Report actual settings, unresolved essentials and whether anything was executed. Do not report setup complete while an unanswered choice still blocks configuration.

If the interview is interrupted, retain answered choices and pending questions in a clearly partial project-local setup note when needed. Do not overwrite a working profile with guessed answers or use a task checkpoint to pretend the underlying work has advanced. On resume, read the note and existing configuration, then continue at the unanswered stage.

Finish with the session-loading guidance in [SKILL.md](../SKILL.md): explain whether a new session is recommended and provide a project-specific continuation prompt. The [customization reference](customization.md) contains field details; [collaboration.md](collaboration.md) covers native registration and collection.

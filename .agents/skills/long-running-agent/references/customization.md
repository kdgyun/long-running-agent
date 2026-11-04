# Project customization

Edit `.long-running-agent/project.json` in the target project. Shared skill code stays reusable. All fields have defaults in `assets/project.json`; use `extensions` for additional project-owned data rather than inventing requirements for every installation.

For agent-led setup, use the [staged interview](setup-interview.md) before applying task-specific settings. Defaults initialize the shell installer's scaffold; they do not replace the user's answers. Review depth, Codex/Claude collaboration and original-log submission are separate choices, not a feature bundle.

| Field | Meaning |
|---|---|
| `project.context_files` | Relevant instructions, task documents and existing plans, preferably relative paths |
| `project.skills` | Optional existing task skills, by name or path; reuse their domain procedures without copying them into the common loop |
| `purpose` | Actual objective, deliverables, completion criteria and non-goals |
| `execution.verification` | Checks chosen for this project; each has `name` and `command` strings |
| `execution.checkpoint_minutes` | Recovery interval, in addition to milestone checkpoints |
| `execution.max_retries` | Bound for repeating the same failed operation |
| `collaboration.enabled`, `peers`, `ownership` | Whether peers are appropriate, which are available, and who owns which files |
| `logging.keep_native_sessions` | Track and verify native parent/child sessions; true by default. Does not disable the CLI's own persistence when false |
| `logging.submission_required` | Whether original conversations must be part of the deliverable; false by default |
| `logging.session_files` | Explicit original log paths selected for this task, never an entire user's history |
| `project_rules` | Requirements derived from this project's instructions and the user's request |
| `extensions` | Optional project-specific structure, such as milestone or submission metadata |
| `extensions.review` | Optional `deep-review` or `multi-ring` procedure; lenses, scope, version refs and local budgets belong to this project |

During setup, ask about review level first and worker selection separately. For a new in-depth review, use the multi-ring procedure without changing the shared execution loop:

```json
{
  "extensions": {
    "review": {
      "protocol": "multi-ring",
      "scope": [],
      "baseline_ref": null,
      "target_ref": null,
      "max_parallel": 2,
      "max_rounds": 2
    }
  }
}
```

Fill scope and versions from the actual review request. The shared [deep-review evidence rules](deep-review.md) cover contracts, dependency paths, failure hypotheses, counterevidence and verified findings; multi-ring uses these rules within its passes. Area coverage and investigation depth complement each other, so do not present them as competing setup choices. Setup selects the procedure; task execution still follows the user's request. A project-owned review skill can be used instead or alongside it when their roles are clear.

Use the [multi-ring configuration](multi-ring-review.md) for the staged procedure. The coordinator first assesses all eight subject areas and records assignment/exclusion reasons. `lenses` define optional explicit project passes; several areas can share a pass. `extra_areas` adds project-owned subjects without changing the shared taxonomy. `max_parallel` limits planned dispatch, `max_rounds` bounds linked follow-up rounds, and neither creates model calls automatically. The global template remains neutral for other task types.

The `deep-review` protocol remains supported for an existing explicit selection or a requested simpler workflow using the shared evidence rules without staged packets. Preserve those choices and existing runs during upgrades. For a new basic review, leave the bundled protocol unselected. These protocol details do not add extra user-facing review levels.

Commands in a profile are **data**, not commands the installer runs. The skill and agent decide which checks fit the current unit. A profile records scope and requirements; it does not expand user authorization.

Record the user's response-language preference in `project_rules` during agent-led setup. For a Korean-speaking user, an appropriate rule is `사용자에게 진행 상황과 결과를 한국어로 설명한다. 코드와 산출물의 언어는 해당 작업의 요구사항을 따른다.` Preserve explicit existing preferences. The shell installer does not infer the language of a conversation, and JSON field names or raw tool output need not be translated.

## Application implementation example

This partial profile can be passed with `setup --profile` after adapting it to actual evidence:

```json
{
  "project": {"type": "web-application", "context_files": ["README.md", "package.json"]},
  "purpose": {
    "objective": "Implement the requested account settings flow",
    "deliverables": ["Working settings flow", "Relevant regression coverage"],
    "completion_criteria": ["Acceptance criteria met", "Affected checks pass"],
    "non_goals": ["Unrequested authentication redesign"]
  },
  "execution": {"verification": [{"name": "affected tests", "command": "npm test -- settings"}]}
}
```

The command above is an example, not a universal npm requirement. For a Python service, documentation repository or research project, discover its own checks and deliverables.

## Review and original-log example

Only when the actual assignment or user requires these:

```json
{
  "purpose": {
    "objective": "Review the provided design and implementation",
    "deliverables": ["Evidence-backed review comments"],
    "non_goals": ["Changing the implementation"]
  },
  "collaboration": {"enabled": true, "peers": ["claude"], "ownership": {"shared_state": "coordinator"}},
  "logging": {"submission_required": true},
  "project_rules": ["Keep the original implementation unchanged"],
  "extensions": {"submission": {"destination": "to be confirmed", "deadline": null}}
}
```

Don't infer deadlines, submission destinations, access grants or a required provider from these examples. Fill them from the actual project. Keep machine-specific paths out of portable defaults; selected native session paths are local project data.

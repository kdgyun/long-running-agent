## Long-running agent workflow

For long-running work, use the `long-running-agent` skill and read:

- `.long-running-agent/project.json` — this project's purpose, checks and optional features
- `.long-running-agent/state.json` — authoritative progress checkpoint
- `.long-running-agent/plan.md` and `.long-running-agent/handoff.md` — plan and recovery context
- `{{skill_path}}/references/runtime.md` — shared execution and recovery procedure

Preserve the project's existing instructions and the user's authorization. Environment setup alone does not start the underlying task. Keep project-specific requirements in the profile rather than changing the shared procedure.

For setup or reconfiguration, follow the skill's staged interview: inspect the project, ask about unresolved purpose, workflow/collaboration and verification/logging choices, then apply the user's answers. Preserve explicit prior choices; do not silently enable optional features or treat scaffold defaults as answers.

For user-facing progress and reports, follow the response-language preference in the profile's `project_rules`; otherwise use the language requested by the user. Keep code, tool output and deliverables in their required languages.

# Optional multi-ring review

Use when the user requests a staged, in-depth review or `extensions.review.protocol` is `multi-ring`. Keep the [deep-review procedure](deep-review.md) for source tracing and evidence quality. “Multi-ring” is this toolkit's local protocol name, not the name of one established research algorithm. [Research and design choices](review-research.md) distinguish the sources from this adaptation.

This is a report-only procedure. It prepares requests and records evidence; it does not invoke models, fix source, publish comments or approve changes. Setup does not start the review. Existing task instructions and execution permission remain authoritative.

## Assess areas before assigning review work

Every new run starts with a coordinator `triage` packet. Read the actual change and relevant requirements before deciding applicability. The eight core subject areas are:

| Area ID | Subject | Focus |
|---|---|---|
| `correctness` | Requirements and functional correctness | Intent, boundary inputs, observable behavior and state transitions |
| `runtime-safety` | Runtime safety and recovery | Missing values, exceptions, timeouts and partial failure |
| `data-concurrency` | Data integrity and concurrency | Transactions, retries, duplicate delivery, races and persisted/read-back consistency |
| `security-privacy` | Security and privacy | Authentication, authorization, trust, validation and sensitive data |
| `compatibility` | Compatibility and change impact | Callers, API/schema changes, configuration branches, feature flags and rollout order |
| `performance-resources` | Performance and resource management | Queries, computation, I/O, scale and resource lifetimes or limits |
| `design-maintainability` | Design and maintainability | Responsibilities, dependencies, complexity and ease of safe future change |
| `tests-operations` | Tests and operational readiness | Meaningful assertions, regressions, diagnostics, monitoring, deployment and rollback |

Assess every area with an `applicable` boolean and a scope-based `reason`. Keep exclusion reasons. Uncertainty about a material risk is a reason to investigate and record a gap, not to silently exclude it. Assign every applicable area to at least one pass; excluded areas must not be assigned.

Areas describe coverage, passes describe requests, and workers execute those requests. Combine related areas into useful passes based on the change. No one-worker-per-area rule applies. The default solo proposal is one free-scope pass; collaborative proposals expose the eight areas and free-scope for the coordinator to group, rather than automatically dispatching nine workers. Use a focused normal review when extra stages add no value.

Free-scope is a supplemental search without a specialist restriction, not a ninth subject category. It is retained automatically in default plans, including when the coordinator groups the other passes. Explicit project `lenses` preserve their IDs and focus texts; triage maps areas onto them without replacing the user's chosen passes. Such an explicit project plan may choose its own free-scope coverage.

Naming, formatting, comments and documentation are shared quality checks, not mandatory additional workers. Use applicable existing mechanical checks when useful and authorized. Add project-specific areas such as accessibility through `extra_areas` rather than modifying the shared code. No fixed stack, employer policy, external tool or finding count is required.

Multiple agents are optional. When useful and authorized, give fresh peers the same source snapshot and independent requests without earlier opinions. Follow `max_parallel` and host capacity; the setting is a coordinator dispatch limit, not a background scheduler or token-cost enforcement. A single coordinator can perform all passes but must not call them independent reviews.

A lens is a unit of coverage, not a particular model. If a worker fails, its request remains pending; another available authorized worker can take that same packet within the project's retry limit. Preserve the failed call's native logs and record the actual replacement reviewer. Do not treat a missing or empty worker result as reviewed coverage. Cross-model checking is optional, not a requirement to buy more models or call every available provider.

## Three rings

| Ring | Work | Evidence |
|---|---|---|
| 1 — discovery | Selected lenses trace behavior beyond changed lines and propose failure conditions | File/line, trigger, impact, source evidence, controls checked, actual coverage and gaps |
| 2 — challenge | Try to disprove every candidate using callers, guards, constraints, framework behavior or a permitted experiment | Supported, dismissed, unresolved, question or duplicate; evidence and static/executed/unresolved method |
| 3 — verification | Recheck important/disputed claims, deduplicate and prepare the draft | Final assessment of every candidate, actual checks, limitations and next action |

Agreement does not confirm a bug. A static causal trace is valid evidence when sufficient; calling it an executed reproduction is not. Keep questions and suggestions separate from defects. A duplicate points to a supported canonical finding. Empty findings are acceptable; unreviewed scope remains a gap.

The final pass cannot silently promote an unresolved/dismissed challenge to a supported defect. Investigate missing evidence in a new bounded round. The script checks recorded structure and source consistency; it does not prove that a claim or self-reported execution is true.

## Project configuration

Add relevant fields to `extensions.review`:

```json
{
  "protocol": "multi-ring",
  "scope": ["src/changed-file.py", "tests/test_changed-file.py"],
  "questions": ["Does retrying preserve the required invariant?"],
  "max_parallel": 2,
  "max_rounds": 2
}
```

Scope entries are explicit relative files, including relevant specifications/tests. For a Git PR, set the real `baseline_ref` and `target_ref` or pass the CLI flags; the target must be checked out. Without explicit scope, the helper derives changed files from that range, including deletions. It never assumes that `main` or the current checkout is the PR implementation. Without Git, select explicit files and omit Git references.

Optional `lenses` are `id`/`focus` objects for project-owned passes. Optional `extra_areas` are `id`/`name`/`focus` objects extending the eight core areas; their IDs cannot replace a core area or a reserved stage. Both kinds of customization are local project settings.

The snapshot covers those files, resolved commits and tracked working-tree changes. Untracked dependencies outside scope and external runtime state are not frozen; add relevant files or record limitations. Hashes are consistency checks, not authenticity certificates.

## Plan, execute and resume

After ordinary toolkit setup:

```bash
python3 <skill-root>/scripts/review.py plan --project <project>
```

This prepares `.long-running-agent/review/<run-id>/run.json` and `requests/triage.md`, without changing the overall task status. Triage is preparation for the three review rings. Link the run file from a normal `lra.py checkpoint --artifact` when beginning the authorized work.

The coordinator reads the triage request and records its raw JSON response: `areas` lists every area's relevance and reason; `passes` contains `id`, `focus` and assigned `areas` IDs. Use `record --pass-id triage` with that response file, then read `ready_passes`. The tool creates first-ring requests only after all applicable areas have an assignment. It checks structural coverage, not whether a relevance judgment is substantively correct.

Perform the returned `ready_passes` yourself or use an authorized [CLI peer](collaboration.md) with the generated request as `--prompt-file`. Native parent/child linkage remains handled by that adapter. Peers return evidence; only the coordinator records shared progress. Do not recursively create more review teams.

Discovery requests specify raw JSON, `source_digest` and required evidence fields. `area_coverage` must cover every assigned area exactly once, with `id`, `status` (`reviewed` or `gap`) and nonempty `evidence`. Explain a gap in the report's `gaps` as well. An empty findings list does not establish that an area was reviewed. A supplemental pass with no subject assignments returns an empty `area_coverage` list and still records its actual inspected paths.

Each finding includes a short `cause_key`, a scoped source file, line range and exact `quote`. The helper checks that the location and quote exist in the current file or explicit baseline. A new target file discovered during review needs a new scope/snapshot; preserve the concern as a gap until then. Supporting dependency references can extend beyond the finding's anchor.

Record the actual result from a project-local file:

```bash
python3 <skill-root>/scripts/review.py record --project <project> \
  --run <run-id> --pass-id <lens-id> --report-file <actual-result.json> \
  --expected-revision <current-revision>
python3 <skill-root>/scripts/review.py status --project <project> --run <run-id>
```

The adapter's `result.md` works directly when its content is raw JSON. Operational evidence files do not replace original conversations. Preserve the CLI/native logs separately.

`record` checks evidence, hashes the report and advances the revision. Completed passes are not repeated after a restart. Challenge requests appear after all lens reports; verification appears after challenge. Every candidate retains an assessment, including dismissed and unresolved concerns. Status can recover missing requests after an interrupted write, preserving conflicting user edits.

Status's `area_coverage` shows unassessed, pending, reviewed, gap or not-applicable subjects, their reasons, assigned passes and actual recorded observations. A substantive area gap keeps the final result incomplete. Older runs without the new taxonomy resume their existing passes and request files; an upgrade does not insert triage into an already-started review.

Grouping is deterministic for a given evidence set: normalized path, side, line range and explicit cause key identify exact duplicates; final justified duplicate links can join related locations. Every member retains its lens, declared reviewer, evidence and assessment. Different causes at the same line remain separate. A supported and dismissed/unresolved assessment in the same group is exposed as a conflict, not silently resolved. This is conservative grouping, not automatic semantic equivalence or a second LLM vote.

## Source changes and stopping

A changed scoped file, commit or tracked working-tree diff makes a run stale. Preserve it and start another bounded round:

```bash
python3 <skill-root>/scripts/review.py plan --project <project> \
  --previous <run-id> --reason "Recheck revised behavior and the unresolved concern"
```

Read the previous final assessments and re-trace persistent, resolved or reopened concerns. Absence from a later report does not prove a finding fixed. The previous run remains linked and intact. `max_rounds` bounds that linked sequence; it is an engineering budget, not a research-derived optimum. Do not repeat identical work without new evidence. At the bound, report remaining issues.

Status distinguishes pending, stale, incomplete, reviewed with findings and reviewed with no findings. `status --require-complete` exits with code 2 for pending/stale/incomplete. “Reviewed” never means zero bugs or approval to merge. Unresolved questions and substantive coverage gaps remain visible; resolve them in another evidenced round rather than erasing an old report.

Use the smallest meaningful check for consequential uncertainty, following actual project requirements and user limits. Not running an irrelevant test is not a gap. Finish when the agreed scope and material hypotheses are addressed, or deliver precise limitations when access, source completeness or budget prevents it. Follow the project's existing draft approval and submission policy.

## Evaluate prompt changes before making them defaults

When the project needs to measure review quality, use representative isolated fixtures with known issues and clean controls. Keep answer keys outside reviewer scope/prompts. Compare a free-scope solo baseline with the selected staged configuration on the same versions and a fixed declared roster; repeat only within the evaluation budget. Record matched true defects, adjudicated false positives, unresolved/unjudged findings, recall of known defects, severity, actual calls and time. A finding outside an incomplete answer key is not automatically false.

Relevant requirements and agent instructions remain necessary. Do not automatically inject unrelated convention/history cards or combine every persona into one prompt. Add retrieved facts only when they resolve a concrete uncertainty, and measure optional extra instructions on the project's fixtures before assuming a gain. Unit tests of this helper establish workflow mechanics, not reviewer accuracy; model-quality evaluation remains an explicitly requested task.

# Long-running Agent

**Keep Codex and Claude work resumable across sessions.**

Project-local skills and a Python CLI for saving progress, recording the next action,
and handing work to a new session. Bring it to an existing repository without
replacing its instructions or adding third-party Python packages.

[한국어](README.ko.md) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Contributing](CONTRIBUTING.md)

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies: standard library](https://img.shields.io/badge/dependencies-standard_library-green)

## Why use it?

A coding session ends halfway through a migration. The next session needs to know
what changed, which checks passed, and what to do next. This toolkit keeps those
answers in your project, alongside the code.

- **Resume with a concrete next step.** Save state, a plan, and a generated handoff;
  recheck the actual files when continuing.
- **Use Codex, Claude, or both.** Install the same self-contained skill in each
  host's project directory. Optional CLI peers return independent read-only reviews.
- **Keep your existing rules.** Setup adds marked sections to `AGENTS.md` and
  `CLAUDE.md`; it preserves the rest and keeps task-specific settings separate.
- **Inspect everything.** State and profiles are JSON, plans and requests are
  Markdown, and the journal is JSONL. The helpers use Python's standard library.

Useful for multi-session implementation, repository reviews, and research or
documentation tasks with explicit deliverables. Actual work runs in your agent
session; this repository provides the workflow and recovery files, not a scheduler
or an always-on agent service.

## Quick start

**Requirements:** Python 3.10+. Use Codex or Claude to perform the agent workflow.
Git is needed for cloning and Git-specific features. There is no `pip install` step.

### 1. Install into an existing project

```bash
git clone https://github.com/kdgyun/long-running-agent.git
cd long-running-agent

python3 .agents/skills/long-running-agent/scripts/lra.py setup \
  --project /absolute/path/to/your-project
```

Replace the path with a directory that already exists. Setup installs both skills,
creates the initial profile and checkpoint, and adds managed instruction sections.
The initial task status is `prepared`. Setup does not call a model or run your
project's commands.

By default, newly created toolkit files are excluded locally through Git's
`.git/info/exclude`. To share the configuration with your team, add
`--visibility tracked`. Already tracked instruction files still appear in diffs.

### 2. Configure the workflow with your agent

Open the **target project** in Codex or Claude and ask:

```text
Use long-running-agent to inspect this project and configure the workflow.
Ask me about the objective, completion criteria, verification, and any optional
review or collaboration settings. Leave the task unstarted until I ask you to begin.
```

If automatic discovery does not select it, invoke `$long-running-agent` in Codex
or `/long-running-agent` in Claude. After setup changes project instructions, open
a new session in the target project to load them at startup.

The setup conversation establishes project requirements. Review depth, peer
collaboration, and transcript submission are separate choices.

### 3. Save progress and continue later

During authorized work, the agent checkpoints completed milestones. You can also
record one directly. Run this from the **target project**, after completing a work unit:

```bash
python3 .agents/skills/long-running-agent/scripts/lra.py checkpoint \
  --project . --status running \
  --summary "Implemented the parser; targeted tests pass." \
  --next "Test malformed input and document the import format."

python3 .agents/skills/long-running-agent/scripts/lra.py status --project .
```

In a new agent session, ask:

```text
Read AGENTS.md and .long-running-agent/project.json, state.json, plan.md,
and handoff.md. Recheck the working tree and referenced artifacts, then continue
from the next action in the checkpoint.
```

Here, `state.json`, `plan.md`, and `handoff.md` are inside `.long-running-agent/`.
Resuming is an explicit request to a new session; the CLI does not start one.

## How it works

```text
Inspect project → Configure → Work → Verify → Checkpoint
                                  ↑               |
                                  └── Resume ─────┘
```

The reusable skill and the project's task data have different jobs:

```text
your-project/
├── AGENTS.md                          # Existing rules + a managed section
├── CLAUDE.md                          # Existing rules + a managed section
├── .agents/skills/long-running-agent/  # Codex skill, scripts, and references
├── .claude/skills/long-running-agent/  # Claude copy of the same skill
└── .long-running-agent/
    ├── project.json                   # Objective, checks, and project rules
    ├── state.json                     # Authoritative checkpoint and revision
    ├── plan.md                        # Task plan
    ├── handoff.md                     # Summary generated from the checkpoint
    └── journal.jsonl                  # Appended after each checkpoint
```

Individual state files are written atomically. A lock serializes checkpoint
writers; `--expected-revision` rejects a stale update. If an interruption leaves the
handoff behind the state, `state.json` is the recovery source. This is not a
transaction across every file in the directory.

Re-running setup preserves the existing profile, plan, and execution state.
Replacing a modified installed skill requires `--upgrade`, which backs up changed
files before replacing them. The complete canonical skill directory is the
portable unit; it can also be copied without cloning the rest of this repository.

## Configure and extend

Start with the [example Python project profile](examples/python-feature.json), or
edit `.long-running-agent/project.json`. A partial profile merges with the current
configuration; explicitly supplied arrays replace the previous arrays.

```bash
# Run from the toolkit clone; adapt the example to your project first.
python3 .agents/skills/long-running-agent/scripts/lra.py setup \
  --project /absolute/path/to/your-project \
  --profile examples/python-feature.json
```

Verification commands are configuration data. The installer does not execute them.

| Need | Read |
|---|---|
| Profile fields, language preferences, task-specific skills | [Customization](.agents/skills/long-running-agent/references/customization.md) |
| Setup questions and preserving existing choices | [Setup interview](.agents/skills/long-running-agent/references/setup-interview.md) |
| Checkpoints, recovery, retries, and completion | [Runtime](.agents/skills/long-running-agent/references/runtime.md) |
| Staged review with evidence and counterevidence | [Multi-ring review](.agents/skills/long-running-agent/references/multi-ring-review.md) |
| Optional CLI peers and original transcript export | [Collaboration](.agents/skills/long-running-agent/references/collaboration.md) |
| Research behind the review procedure | [Review research](.agents/skills/long-running-agent/references/review-research.md) |

Multi-ring review separates area review, counterevidence, and final reconciliation.
It can be run by one agent; planning a review does not dispatch models. CLI peers
require explicit project configuration and an already running task.

## Commands

These commands use `scripts/lra.py` from the installed skill:

| Command | Purpose |
|---|---|
| `inspect --project .` | List relevant project files and existing skills |
| `setup --project .` | Install skills and initialize or update the project profile |
| `doctor --project .` | Check the setup files and managed instruction sections |
| `status --project .` | Read the objective and current checkpoint |
| `checkpoint --project . --summary "..." --next "..."` | Save progress and regenerate the handoff |
| `session-register --project . --provider codex` | Register the current native session |
| `sessions --project . --require-complete` | Check registered native session links |
| `bundle --project .` | Export selected original transcripts after sessions finish |

Use `python3 .agents/skills/long-running-agent/scripts/lra.py <command> --help`
for flags. `review.py` plans and records review passes; `peer.py` invokes configured
CLI peers. Their procedures are linked above.

Transcript bundles contain original conversations and may contain sensitive data.
Inspect them before sharing. Export checks known session links and file hashes;
it does not certify that every conversation used outside the toolkit was registered.

## Contributing

Run the tests without model calls or external services:

```bash
python3 -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the repository layout, development checks,
and useful contributions. Bug reproductions, small workflow improvements, and
examples from real projects are welcome.

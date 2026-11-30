# Contributing

Thanks for helping improve Long-running Agent. Small fixes, reproducible bug
reports, and practical examples are useful contributions.

## Develop locally

Use Python 3.10+ and Git. No third-party Python packages are required.

```bash
git clone https://github.com/kdgyun/long-running-agent.git
cd long-running-agent
python3 -m unittest discover -s tests -v
```

The test suite uses temporary projects and mocked agent CLIs. It must not depend
on your real Codex or Claude history, credentials, or a paid model invocation.

## Find the relevant code

| Path | Responsibility |
|---|---|
| `.agents/skills/long-running-agent/SKILL.md` | Canonical agent instructions |
| `scripts/lra.py` inside that skill | Setup, profiles, checkpoints, health checks, and export |
| `scripts/review.py` | Review planning, evidence validation, and reconciliation |
| `scripts/peer.py` | Opt-in CLI peer calls and their outcomes |
| `scripts/session_logs.py` | Native session discovery and parent/child verification |
| `assets/` and `references/` inside that skill | Installed templates and task-specific guidance |
| `tests/` | Offline regression tests |
| `.claude/skills/long-running-agent/SKILL.md` | Repository entry pointing to the canonical skill |

Keep the canonical skill self-contained: copying its directory should be enough
to use it in another project. Test relocation when a change touches installation
or bundled paths.

## Make a focused change

1. Work on a branch in your fork.
2. For a behavior change, reproduce the issue with an offline test and fix it.
3. Run the full test command above. Verify any documented commands you change.
4. Update both READMEs when the quick start or public behavior changes.
5. In your pull request, explain the problem, resulting behavior, and checks run.

Existing project instructions, user profiles, plans, and session history must
survive setup and upgrades. Keep project-specific languages, models, and services
out of shared defaults. Use the standard library unless there is a concrete need
to reconsider the dependency policy.

For a useful manual check, install into a disposable directory, create a
checkpoint, then run setup again. The objective and progress should survive.
`setup` prepares files; model calls and project-command execution require a
separate authorized task.

## Report a problem or propose an improvement

[Open an issue](https://github.com/kdgyun/long-running-agent/issues/new/choose)
with the command, Python version, expected behavior, and actual output. Use a
minimal temporary project when possible. For a feature, describe the workflow it
would support and how you handle it today.

Share sanitized output, not API keys, credentials, or original private
conversation logs. Never attach a transcript bundle without reviewing its contents.

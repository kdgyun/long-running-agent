# Optional peer collaboration and original logs

Use a peer when it has a useful role and collaboration is authorized. The active session coordinates regardless of whether it is Codex or Claude. Set `collaboration.enabled` and `peers` in the project profile; missing peer CLIs do not prevent single-agent work.

Native session tracking is enabled by default through `logging.keep_native_sessions`. A project may opt out of toolkit tracking by setting both `keep_native_sessions` and `submission_required` to false; that mode does not require parent registration. It does not disable the CLI's own native persistence. Required submissions or explicit parent arguments activate tracking and the registration/verification steps below.

Write an explicit request file in the target project. Include the objective, relevant version references, file scope, questions, output/evidence requirements, and file ownership. Prefer an independent read before giving the peer your conclusions. Recheck returned claims against the real project and resolve disagreements using evidence.

## Register the actual coordinator

Registration reads a native transcript and records its ID/path in `.long-running-agent/session-links.json`. It does not write to the native transcript or change global settings. Do this once per new coordinator session; earlier task roots remain in the index.

Inside a Codex task, the actual `CODEX_THREAD_ID` can identify the coordinator:

```bash
python3 <skill-root>/scripts/lra.py session-register --project <project> --provider codex
```

For either host, pass the actual `--session-id` or `--native-file` explicitly when the ID is not available from the host. For example, replace the example path below with the real native file:

```bash
python3 <skill-root>/scripts/lra.py session-register --project <project> --provider claude --native-file /actual/native/session.jsonl
```

The last explicitly registered coordinator is the adapter's active parent. Do not select the newest session or another task with the same cwd. If several independent chats or forks were used for the task, register each as another root.

## Invoke a peer

The adapter invokes an installed CLI without choosing a model or changing global settings:

```bash
python3 <skill-root>/scripts/peer.py --project <project> --provider claude --prompt-file <request.md> --dry-run
python3 <skill-root>/scripts/peer.py --project <project> --provider claude --prompt-file <request.md>
```

Use `--provider codex` for a Codex peer. The adapter is a **read-only review partner**; it is not the main execution loop and does not permit recursive delegation. For implementation workers or custom tools, use the host's existing delegation facilities with explicit scope and ownership instead of weakening this adapter. CLI availability is checked separately from authentication or a successful model invocation.

Each invocation records the exact input, CLI events, stderr, exit status, extracted session ID, parent identity, invocation ID and convenient final output under `.long-running-agent/logs/`. The parent/child endpoints are also indexed in `session-links.json`. Optional `--parent-provider` and `--parent-session-id` select an explicitly known parent instead of the registered active parent. Optional `--call-id` supplies a fresh invocation UUID so it can also appear in the caller's command.

The child receives an `LRA_SESSION_LINK` line as part of its actual user input. Its own CLI writes that input to its native transcript. The returned invocation/session IDs also appear in the parent's tool result when the host records it. This supplies witnesses in both originals without directly editing either file. A timeout preserves partial logs and returns a failure; failed calls remain in the index.

Claude receives only Read/Glob/Grep and an empty MCP configuration. Codex uses its read-only sandbox and receives the same scope instruction. Codex may retain user-configured integrations; if the project's policy needs stricter tool isolation, configure the host before using it. Read-only filesystem access is not a guarantee that every externally configured integration is read-only.

## Verify the session graph

```bash
python3 <skill-root>/scripts/lra.py sessions --project <project> --require-complete
```

This writes `.long-running-agent/sessions-manifest.json` with selected native paths, relationship checks and issues. It checks parent and child IDs against native headers and compares invocation markers in the child's real input with the parent's native tool records. Right before the caller's tool result is written, a parent witness can legitimately be pending; recheck after the peer returns.

Supported discovery follows Codex `parent_thread_id`/legacy spawn metadata in active and archived JSONL stores, plus recognized native spawn results; Claude subagent files are read recursively from the selected session's `subagents/` directory, with their IDs checked. Missing expected child logs, unfinished calls, invalid JSONL, unknown spawn results and legacy adapter runs without links are reported. A same cwd, session-family ID, or nearby timestamp alone is not grounds to include another session.

Verification is bounded to registered roots, recorded adapter invocations and supported native metadata. It cannot certify an unregistered independent chat, a cross-CLI call made outside this adapter, or an unsupported future storage format. Register extra roots explicitly and inspect reported gaps. Hooks and global settings are not installed or changed.

## Original session exports

The default profile does not require transcript submission. When required, finish the task and its subagents, then close/finish the task sessions. Run the final collection from an ordinary terminal: an agent cannot include its own not-yet-written closing response in a ZIP it is still creating.

With registered sessions, export the verified native graph:

```bash
python3 <skill-root>/scripts/lra.py bundle --project <project>
```

By default, an incomplete known graph blocks export. `--allow-incomplete` is an explicit partial export and leaves the issues and incomplete status in the manifest; it does not certify completeness. The tool never recreates a missing native file.

For other hosts or a deliberately manual collection, explicitly select original files through `logging.session_files` or:

```bash
python3 <skill-root>/scripts/lra.py bundle --project <project> --session-file /actual/native/session.jsonl
```

Repeat `--session-file` for multiple originals. Manual selections remain labeled as manual in the manifest rather than automatically certified. With a registered graph, manual files supplement it and do not bypass its missing-link checks.

The ZIP contains native originals unchanged and a manifest with paths, IDs, relationships and SHA-256 hashes. Project-local peer traces are excluded unless `--include-peer-traces` is requested and remain supplemental. Native files are read only; a file changing during copy aborts the export. Hashes verify copy integrity, not prior authenticity. Nothing is uploaded. Do not replace raw conversations with summaries or copy unrelated global history.

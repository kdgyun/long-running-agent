#!/usr/bin/env python3
"""Opt-in read-only CLI peers; no API SDK, model override, or global config writes."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

import lra
import session_logs


def command_for(provider, binary, root, session_id):
    if provider == "claude":
        return [binary, "-p", "--output-format", "stream-json", "--verbose",
                "--tools", "Read,Glob,Grep", "--allowedTools", "Read,Glob,Grep",
                "--permission-mode", "dontAsk", "--setting-sources", "project",
                "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
                "--session-id", session_id]
    return [binary, "exec", "--json", "--sandbox", "read-only", "-C", str(root), "-"]


def parse_events(path, provider):
    completed, failed, text, session_id = False, False, "", None
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            if provider == "claude" and kind == "result":
                completed = not event.get("is_error", False)
                failed = bool(event.get("is_error", False))
                text = str(event.get("result", ""))
                session_id = event.get("session_id")
            if provider == "codex":
                if kind == "thread.started":
                    session_id = event.get("thread_id")
                elif kind == "turn.completed":
                    completed = True
                elif kind in ("turn.failed", "error"):
                    failed = True
                elif kind == "item.completed" and event.get("item", {}).get("type") == "agent_message":
                    text = str(event["item"].get("text", ""))
    return {"completed": completed and not failed and bool(text.strip()),
            "text": text, "session_id": session_id}


def run(args):
    root = lra.project_path(args.project)
    profile = lra.read_json(lra.within(root, Path(lra.STATE_DIR) / "project.json"))
    state = lra.read_json(lra.within(root, Path(lra.STATE_DIR) / "state.json"))
    lra.validate_profile(profile)
    lra.validate_state(state)
    selected = Path(args.prompt_file).expanduser()
    selected = selected if selected.is_absolute() else root / selected
    prompt_file = lra.within(root, selected.relative_to(root))
    if not prompt_file.is_file():
        raise ValueError("The explicit request must be a file inside this project.")
    request = prompt_file.read_text(encoding="utf-8")
    if not request.strip():
        raise ValueError("The request is empty.")
    binary = shutil.which(args.provider)
    if not binary:
        raise ValueError(f"{args.provider} CLI is unavailable; no peer was invoked.")
    session_id = str(uuid.uuid4())
    command = command_for(args.provider, binary, root, session_id)
    enabled = profile["collaboration"]["enabled"] and args.provider in profile["collaboration"]["peers"]
    tracking = (profile["logging"]["keep_native_sessions"] or profile["logging"]["submission_required"]
                or bool(getattr(args, "parent_provider", None)) or bool(getattr(args, "parent_session_id", None)))
    if args.dry_run:
        saved_parent = session_logs.registry(root).get("active_parent") if tracking else None
        parent = session_logs.parent_for(root, getattr(args, "parent_provider", None),
                                         getattr(args, "parent_session_id", None)) if (
            tracking and (saved_parent or getattr(args, "parent_provider", None) or getattr(args, "parent_session_id", None))) else None
        return {"command": command, "project": str(root), "request": str(prompt_file),
                "collaboration_enabled": enabled, "task_status": state["status"],
                "parent": parent, "parent_registration_required": tracking and parent is None,
                "model_called": False, "authentication_checked": False}
    if not enabled:
        raise ValueError("Enable this peer in the project collaboration profile before invoking it.")
    if state["status"] != "running":
        raise ValueError("The project is not running. Setup alone does not authorize task execution.")
    if args.provider == "claude" and tracking:
        disabled = os.environ.get("CLAUDE_CODE_SKIP_PROMPT_HISTORY", "").lower()
        if disabled not in ("", "0", "false", "no", "off"):
            raise ValueError("Claude native session saving is disabled by CLAUDE_CODE_SKIP_PROMPT_HISTORY.")
    parent = None
    if tracking:
        parent = session_logs.parent_for(root, getattr(args, "parent_provider", None),
                                         getattr(args, "parent_session_id", None))
        native_parent = session_logs.locate(parent)
        parent = session_logs.register(root, parent["provider"], parent["session_id"],
                                       native_parent["native_path"])
    call_id = str(uuid.UUID(args.call_id)) if getattr(args, "call_id", None) else str(uuid.uuid4())
    if tracking and call_id in session_logs.registry(root)["calls"]:
        raise ValueError("This invocation ID already exists. Use a new --call-id.")
    payload = (
        (session_logs.marker(call_id, parent) + "\n\n" if parent else "") +
        "You are an independent read-only peer for the active coordinator.\n"
        "Read this project's AGENTS.md and .long-running-agent/project.json first.\n"
        "Respect the request scope, existing instructions, and user authorization.\n"
        "Do not edit files, delegate recursively, publish, or submit anything.\n"
        "Return evidence, outcomes, and uncertainties; the coordinator will integrate them.\n\n"
        + request)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:10]
    output = lra.within(root, Path(lra.STATE_DIR) / "logs" / args.provider / run_id)
    output.mkdir(parents=True)
    lra.atomic_write(output / "prompt.txt", payload.encode())
    metadata = {"provider": args.provider, "command": command, "started_at": lra.now(),
                "status": "running", "session_id": session_id if args.provider == "claude" else None,
                "call_id": call_id, "parent_provider": parent["provider"] if parent else None,
                "parent_session_id": parent["session_id"] if parent else None,
                "parent_native_path": parent["native_path"] if parent else None,
                "session_tracking": "native" if tracking else "disabled_by_project",
                "native_export_included": False}
    lra.atomic_write(output / "metadata.json", lra.encoded(metadata))
    call = {"call_id": call_id, "parent": parent,
            "child": {"provider": args.provider, "session_id": metadata["session_id"]},
            "run_dir": str(output.relative_to(root)), "status": "running",
            "started_at": metadata["started_at"]}
    if tracking:
        session_logs.record_call(root, call)
    print(f"Peer started; logs: {output}", file=sys.stderr, flush=True)
    code = 1
    try:
        with (output / "events.jsonl").open("wb") as events, (output / "stderr.txt").open("wb") as errors:
            result = subprocess.run(command, cwd=root, input=payload.encode(),
                                    stdout=events, stderr=errors, timeout=args.timeout, check=False)
        code = result.returncode
        metadata["status"] = "completed" if code == 0 else "failed"
    except subprocess.TimeoutExpired:
        code, metadata["status"] = 124, "timed_out"
    except KeyboardInterrupt:
        code, metadata["status"] = 130, "interrupted"
    except OSError as error:
        metadata["error"] = str(error)
        metadata["status"] = "failed"
    finally:
        events = output / "events.jsonl"
        parsed = parse_events(events, args.provider) if events.exists() else {"completed": False, "text": "", "session_id": None}
        if parsed["session_id"]:
            metadata["session_id"] = parsed["session_id"]
        if tracking:
            try:
                native_child = session_logs.locate(session_logs.endpoint(args.provider, metadata["session_id"]))
                witness = session_logs.inspect_native(native_child, {call_id})["markers"].get(call_id, {})
                metadata["native_session"] = {
                    "path": native_child["native_path"], "session_id_matched": True,
                    "input_link_matched": witness.get("parent_provider") == parent["provider"]
                    and witness.get("parent_session_id") == parent["session_id"]}
            except (ValueError, OSError) as error:
                metadata["native_session"] = {"verified": False, "reason": str(error)}
        else:
            metadata["native_session"] = {"tracking": "disabled_by_project"}
        if parsed["text"]:
            lra.atomic_write(output / "result.md", (parsed["text"] + "\n").encode())
        if metadata["status"] == "completed" and not parsed["completed"]:
            code, metadata["status"] = 1, "incomplete_or_error_result"
        metadata.update({"finished_at": lra.now(), "exit_code": code})
        lra.atomic_write(output / "metadata.json", lra.encoded(metadata))
        call.update({"child": {"provider": args.provider, "session_id": metadata["session_id"]},
                     "status": metadata["status"], "exit_code": code,
                     "finished_at": metadata["finished_at"]})
        if tracking:
            session_logs.record_call(root, call)
    return {"exit_code": code, "status": metadata["status"], "logs": str(output),
            "call_id": call_id, "parent": parent, "session_id": metadata["session_id"],
            "native_session": metadata["native_session"],
            "native_export_included": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--provider", choices=("codex", "claude"), required=True)
    parser.add_argument("--prompt-file", required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--parent-provider", choices=("codex", "claude"))
    parser.add_argument("--parent-session-id")
    parser.add_argument("--call-id", help="Optional unique invocation UUID, also visible in the parent command")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        result = run(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result.get("exit_code", 0)
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

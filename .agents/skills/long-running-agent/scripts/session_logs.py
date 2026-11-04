"""Read-only native transcript discovery and a project-local session index.

The index supplies locators. Verification always reads the native files again.
It is not a tamper-proof audit trail or a replacement for a native transcript.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time

PREFIX = "LRA_SESSION_LINK "
INDEX_NAME = "session-links.json"
PROVIDERS = ("codex", "claude")


def endpoint(provider, session_id):
    if provider not in PROVIDERS or not isinstance(session_id, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,159}", session_id):
        raise ValueError("A provider and an exact, nonempty native session ID are required.")
    return {"provider": provider, "session_id": session_id}


def storage_root(provider):
    if provider == "codex":
        return Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser().resolve()
    return Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))).expanduser().resolve()


def node_key(node):
    key = node["provider"] + ":" + node["session_id"]
    return key + ":agent:" + node["agent_id"] if node.get("agent_id") else key


def events(path, digest=None):
    with path.open("rb") as stream:
        for number, line in enumerate(stream, 1):
            if digest is not None:
                digest.update(line)
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except ValueError as error:
                raise ValueError(f"Invalid or unfinished native JSONL at {path.name}:{number}") from error
            if isinstance(value, dict):
                yield value


def metadata(provider, path):
    path = Path(path)
    base = storage_root(provider)
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(base):
        return None
    # Inspect only bounded header metadata, not unrelated conversation bodies.
    with path.open("rb") as stream:
        for _ in range(64):
            line = stream.readline(2 * 1024 * 1024 + 1)
            if not line or len(line) > 2 * 1024 * 1024:
                return None
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if provider == "codex" and event.get("type") == "session_meta":
                data = event.get("payload", {})
                if not isinstance(data, dict) or not isinstance(data.get("id"), str):
                    return None
                source = data.get("source")
                legacy = {}
                if isinstance(source, dict) and isinstance(source.get("subagent"), dict):
                    legacy = source["subagent"].get("thread_spawn", {})
                if not isinstance(legacy, dict):
                    legacy = {}
                parent = data.get("parent_thread_id") or legacy.get("parent_thread_id")
                return {**endpoint(provider, data["id"]), "native_path": str(path.resolve()),
                        "parent_id": parent if isinstance(parent, str) else None,
                        "family_id": data.get("session_id"), "cwd": data.get("cwd"),
                        "storage_root": str(base), "agent_id": None}
            if provider == "claude" and isinstance(event.get("sessionId"), str):
                return {**endpoint(provider, event["sessionId"]), "native_path": str(path.resolve()),
                        "parent_id": None, "family_id": event["sessionId"],
                        "cwd": event.get("cwd"), "storage_root": str(base),
                        "agent_id": event.get("agentId") if isinstance(event.get("agentId"), str) else None}
    return None


def codex_index():
    result = []
    base = storage_root("codex")
    for name in ("sessions", "archived_sessions"):
        folder = base / name
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.jsonl")):
            try:
                item = metadata("codex", path)
            except (OSError, ValueError):
                item = None
            if item:
                result.append(item)
    return result


def locate(session, index=None):
    provider, session_id = session["provider"], session["session_id"]
    endpoint(provider, session_id)
    if provider == "codex":
        if index is None:
            paths = []
            for directory in ("sessions", "archived_sessions"):
                base = storage_root(provider) / directory
                if base.is_dir():
                    paths.extend(base.rglob("*" + session_id + ".jsonl"))
            matches = [item for path in paths if (item := metadata(provider, path))
                       and item["session_id"] == session_id]
        else:
            matches = [item for item in index if item["session_id"] == session_id]
    else:
        base = storage_root(provider) / "projects"
        paths = base.glob("*/" + session_id + ".jsonl") if base.is_dir() else []
        matches = [item for path in paths if (item := metadata(provider, path))
                   and item["session_id"] == session_id and not item.get("agent_id")]
    hint = session.get("native_path")
    if hint:
        preferred = [item for item in matches if item["native_path"] == str(Path(hint).expanduser().resolve())]
        if preferred:
            matches = preferred
    if len(matches) != 1:
        reason = "not found" if not matches else "ambiguous; select an exact native file"
        raise ValueError(f"Native transcript {reason}: {provider}:{session_id}")
    return matches[0]


def registry(project):
    import lra
    path = lra.within(project, Path(lra.STATE_DIR) / INDEX_NAME)
    if not path.exists():
        return {"schema_version": 1, "roots": [], "active_parent": None, "calls": {}}
    data = lra.read_json(path)
    if data.get("schema_version") != 1 or not isinstance(data.get("roots"), list) or not isinstance(data.get("calls"), dict):
        raise ValueError("Unsupported or malformed session-links.json.")
    return data


@contextmanager
def registry_lock(project):
    import lra
    path = lra.within(project, Path(lra.STATE_DIR) / "session-links.lock")
    descriptor = None
    for attempt in range(4):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except FileExistsError:
            if attempt == 3:
                raise ValueError("Session index is locked; inspect its owner before clearing it.")
            time.sleep(0.05)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid(), "created_at": datetime.now(timezone.utc).isoformat()}, stream)
        yield
    finally:
        path.unlink(missing_ok=True)


def save_registry(project, data):
    import lra
    lra.atomic_write(lra.within(project, Path(lra.STATE_DIR) / INDEX_NAME), lra.encoded(data))


def register(project, provider, session_id=None, native_file=None):
    if native_file:
        item = metadata(provider, Path(native_file).expanduser())
        if not item or item.get("agent_id"):
            raise ValueError("The selected file is not a supported native main-session transcript.")
        if session_id and item["session_id"] != session_id:
            raise ValueError("Selected native file has a different session ID.")
        session_id = item["session_id"]
    elif not session_id and provider == "codex":
        session_id = os.environ.get("CODEX_THREAD_ID")
    item = locate({**endpoint(provider, session_id), **({"native_path": str(native_file)} if native_file else {})})
    selected = {**endpoint(provider, item["session_id"]), "native_path": item["native_path"]}
    with registry_lock(project):
        data = registry(project)
        if not any(node_key(root) == node_key(selected) for root in data["roots"]):
            data["roots"].append(selected)
        data["active_parent"] = selected
        save_registry(project, data)
    return selected


def parent_for(project, provider=None, session_id=None):
    if bool(provider) != bool(session_id):
        raise ValueError("Provide both --parent-provider and --parent-session-id.")
    if provider:
        return endpoint(provider, session_id)
    parent = registry(project).get("active_parent")
    if not parent:
        raise ValueError("Register the current coordinator with session-register before invoking a peer.")
    return {**endpoint(parent["provider"], parent["session_id"]), **({"native_path": parent["native_path"]} if parent.get("native_path") else {})}


def record_call(project, call):
    with registry_lock(project):
        data = registry(project)
        previous = data["calls"].get(call["call_id"])
        if previous and previous.get("parent") != call.get("parent"):
            raise ValueError("Invocation ID already belongs to another parent.")
        data["calls"][call["call_id"]] = call
        save_registry(project, data)


def marker(call_id, parent):
    return PREFIX + json.dumps({"schema_version": 1, "call_id": call_id,
                                "parent_provider": parent["provider"],
                                "parent_session_id": parent["session_id"]}, separators=(",", ":"))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)


def inspect_native(item, call_ids):
    """Extract native invocation witnesses and expected internal-agent IDs."""
    markers, tool_tokens, expected = {}, set(), set()
    spawn_calls, spawn_results = {}, {}
    source = Path(item["native_path"])
    before = source.stat()
    digest = hashlib.sha256()
    for event in events(source, digest):
        user_parts, tool_parts = [], []
        if item["provider"] == "codex" and event.get("type") == "response_item":
            payload = event.get("payload", {})
            if not isinstance(payload, dict):
                continue
            if payload.get("type") == "message" and payload.get("role") == "user":
                user_parts.append(payload.get("content"))
            if payload.get("type") in ("function_call", "function_call_output", "custom_tool_call", "custom_tool_call_output"):
                tool_parts.append(payload)
            if payload.get("type") == "function_call" and str(payload.get("name", "")).split(".")[-1] == "spawn_agent":
                spawn_calls[payload.get("call_id")] = True
            if payload.get("type") == "function_call_output":
                spawn_results[payload.get("call_id")] = payload.get("output")
        elif item["provider"] == "claude":
            message = event.get("message", {})
            content = message.get("content", []) if isinstance(message, dict) else []
            if isinstance(content, str) and event.get("type") == "user":
                user_parts.append(content)
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text" and event.get("type") == "user":
                        user_parts.append(block.get("text", ""))
                    if block.get("type") in ("tool_use", "tool_result"):
                        tool_parts.append(block)
                    if block.get("type") == "tool_use" and block.get("name") in ("Agent", "Task"):
                        spawn_calls[block.get("id")] = True
                    if block.get("type") == "tool_result":
                        structured = event.get("toolUseResult", {})
                        agent_id = structured.get("agentId") if isinstance(structured, dict) else None
                        spawn_results[block.get("tool_use_id")] = (
                            {"agent_id": agent_id} if agent_id else block)
        for text in strings(user_parts):
            for line in text.splitlines():
                if line.startswith(PREFIX):
                    try:
                        data = json.loads(line[len(PREFIX):])
                    except ValueError:
                        continue
                    if isinstance(data, dict) and isinstance(data.get("call_id"), str):
                        markers[data["call_id"]] = data
        for text in strings(tool_parts):
            tool_tokens.update(call_id for call_id in call_ids if call_id in text)
    unresolved = 0
    for call_id in spawn_calls:
        result = spawn_results.get(call_id)
        parsed = result
        if isinstance(result, str):
            try:
                parsed = json.loads(result)
            except ValueError:
                parsed = None
        ids = set()
        if isinstance(parsed, dict):
            for key in ("agent_id", "agentId"):
                if isinstance(parsed.get(key), str) and parsed[key]:
                    ids.add(parsed[key])
        if not ids:
            for text in strings(result):
                ids.update(re.findall(r"\bagentId:\s*([A-Za-z0-9_-]+)", text))
        if ids:
            expected.update(ids)
        elif isinstance(parsed, dict) and (parsed.get("is_error") or parsed.get("error")):
            continue
        else:
            unresolved += 1
    after = source.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("Native transcript changed during inspection; finish the session and retry.")
    return {"markers": markers, "tool_tokens": tool_tokens,
            "expected_agents": expected, "unresolved_spawns": unresolved,
            "source_sha256": digest.hexdigest(), "source_bytes": after.st_size}


def inventory(project):
    """Verify the bounded graph of registered roots and recorded peer calls."""
    import lra
    data = registry(project)
    issues, edges, nodes, analyses = [], [], {}, {}
    calls = data["calls"]
    call_ids = set(calls)
    if not data["roots"]:
        issues.append({"kind": "no_registered_roots"})
    indexed = codex_index() if any(root.get("provider") == "codex" for root in data["roots"]) or any(
        call.get("child", {}).get("provider") == "codex" for call in calls.values()) else []
    queue = list(data["roots"])
    for call in calls.values():
        if isinstance(call.get("parent"), dict):
            queue.append(call["parent"])
        child = call.get("child")
        if isinstance(child, dict) and child.get("session_id"):
            queue.append(child)
        else:
            issues.append({"kind": "missing_child_session_id", "call_id": call.get("call_id")})
        if call.get("status") == "running":
            issues.append({"kind": "unfinished_peer_call", "call_id": call.get("call_id")})
    attempted = set()
    while queue:
        selected = queue.pop(0)
        try:
            selected_key = node_key(selected)
            if selected_key in attempted:
                continue
            attempted.add(selected_key)
            item = selected if selected.get("agent_id") else locate(selected, indexed)
            nodes[selected_key] = item
            observed = inspect_native(item, call_ids)
            analyses[selected_key] = observed
            if observed["unresolved_spawns"]:
                issues.append({"kind": "unresolved_native_spawn", "session": selected_key,
                               "count": observed["unresolved_spawns"]})
            if item["provider"] == "codex":
                children = [child for child in indexed if child.get("parent_id") == item["session_id"]]
                # Family IDs or the same cwd alone do not prove a task relationship.
                by_id = {child["session_id"]: endpoint("codex", child["session_id"]) for child in children}
                for agent_id in observed["expected_agents"]:
                    by_id.setdefault(agent_id, endpoint("codex", agent_id))
                for child in by_id.values():
                    edges.append({"kind": "native_codex_descendant", "parent": selected_key,
                                  "child": node_key(child)})
                    queue.append(child)
            elif not item.get("agent_id"):
                native = Path(item["native_path"])
                subagents = native.with_suffix("") / "subagents"
                discovered = set()
                for path in sorted(subagents.rglob("*.jsonl")) if subagents.is_dir() else []:
                    child = metadata("claude", path)
                    if not child or child["session_id"] != item["session_id"] or not child.get("agent_id"):
                        issues.append({"kind": "unrecognized_claude_subagent", "path": str(path)})
                        continue
                    discovered.add(child["agent_id"].removeprefix("agent-"))
                    edges.append({"kind": "native_claude_subagent", "parent": selected_key,
                                  "child": node_key(child)})
                    queue.append(child)
                for agent_id in observed["expected_agents"]:
                    if agent_id.removeprefix("agent-") not in discovered:
                        issues.append({"kind": "missing_claude_subagent", "session": selected_key,
                                       "agent_id": agent_id})
        except (ValueError, OSError, KeyError) as error:
            issues.append({"kind": "native_lookup_or_parse_failed", "session": selected.get("session_id"),
                           "reason": str(error)})
    # A nested Claude agent can itself spawn more agents in the same session folder.
    for key, observed in analyses.items():
        if nodes[key]["provider"] == "claude" and nodes[key].get("agent_id"):
            available = {node["agent_id"].removeprefix("agent-") for node in nodes.values()
                         if node["provider"] == "claude" and node["session_id"] == nodes[key]["session_id"]
                         and node.get("agent_id")}
            for agent_id in observed["expected_agents"]:
                if agent_id.removeprefix("agent-") not in available:
                    issues.append({"kind": "missing_claude_subagent", "session": key, "agent_id": agent_id})
    for call_id, call in calls.items():
        parent, child = call.get("parent", {}), call.get("child", {})
        if not parent.get("session_id") or not child.get("session_id"):
            continue
        parent_key, child_key = node_key(parent), node_key(child)
        parent_seen = call_id in analyses.get(parent_key, {}).get("tool_tokens", set())
        witness = analyses.get(child_key, {}).get("markers", {}).get(call_id, {})
        child_seen = witness.get("parent_provider") == parent["provider"] and witness.get("parent_session_id") == parent["session_id"]
        edges.append({"kind": "cross_cli", "call_id": call_id, "parent": parent_key, "child": child_key,
                      "parent_native_tool_witness": parent_seen, "child_native_input_witness": child_seen,
                      "verified": parent_seen and child_seen})
        if not parent_seen or not child_seen:
            issues.append({"kind": "unverified_cross_cli_link", "call_id": call_id,
                           "parent_witness": parent_seen, "child_witness": child_seen})
    # Old adapter runs without parent linkage must not silently disappear from the export.
    logs = project / lra.STATE_DIR / "logs"
    for path in sorted(logs.glob("*/*/metadata.json")) if logs.is_dir() else []:
        try:
            saved = lra.read_json(path)
        except (OSError, ValueError) as error:
            issues.append({"kind": "unreadable_adapter_metadata", "path": str(path), "reason": str(error)})
            continue
        if saved.get("call_id") not in calls:
            issues.append({"kind": "unlinked_adapter_run", "path": str(path)})
    files = [{"provider": node["provider"], "session_id": node["session_id"],
              "agent_id": node.get("agent_id"), "path": node["native_path"],
              "verified_sha256": analyses.get(node_key(node), {}).get("source_sha256"),
              "member": "native/" + node["provider"] + "/" +
                        Path(node["native_path"]).relative_to(node["storage_root"]).as_posix()}
             for node in nodes.values()]
    report = {"schema_version": 1, "created_at": lra.now(),
              "scope": "registered roots, recorded CLI calls, and supported native descendant records",
              "complete": not issues, "roots": data["roots"], "edges": edges,
              "files": files, "issues": issues,
              "authenticity": "Native metadata and call witnesses are checked; this is not cryptographic attestation."}
    lra.atomic_write(lra.within(project, Path(lra.STATE_DIR) / "sessions-manifest.json"), lra.encoded(report))
    return report

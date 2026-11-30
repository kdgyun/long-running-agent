#!/usr/bin/env python3
"""Portable project setup and durable checkpoints. Python standard library only."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
import zipfile


SKILL = Path(__file__).resolve().parents[1]
NAME = "long-running-agent"
STATE_DIR = ".long-running-agent"
BEGIN = "<!-- long-running-agent:begin -->"
END = "<!-- long-running-agent:end -->"
HOSTS = {"codex": ".agents/skills", "claude": ".claude/skills"}
STATUSES = ("prepared", "running", "waiting", "paused", "complete")


def now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def read_json(path):
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def merge(base, patch):
    result = deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def project_path(value):
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Project directory does not exist: {root}")
    if root.is_relative_to(SKILL):
        raise ValueError("The skill directory itself cannot be a target project.")
    return root


def within(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"Path leaves the project: {path}")
    for candidate in (path, *path.parents):
        if candidate == root:
            break
        if candidate.is_symlink():
            raise ValueError(f"Refusing to modify a symlink: {candidate}")
    return path


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if path.is_file() else 0o644
    descriptor, temporary = tempfile.mkstemp(prefix=".lra-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def managed(original, body, begin=BEGIN, end=END):
    """Replace only our marked region; reject ambiguous/malformed ownership."""
    if original.count(begin) != original.count(end) or original.count(begin) > 1:
        raise ValueError("Malformed or duplicate long-running-agent managed section.")
    eol = "\r\n" if "\r\n" in original else "\n"
    block = "" if body is None else begin + eol + body.strip().replace("\n", eol) + eol + end
    if begin in original:
        start, end_start = original.index(begin), original.index(end)
        if start > end_start:
            raise ValueError("Managed section markers are reversed.")
        finish = end_start + len(end)
        return original[:start] + block + original[finish:]
    if body is None:
        return original
    separator = "" if not original else (eol if original.endswith(eol) else eol + eol)
    return original + separator + block + eol


def add_change(changes, path, content):
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    if not path.exists() or path.read_bytes() != content:
        changes[path] = content


def validate_profile(profile):
    if profile.get("schema_version") != 1:
        raise ValueError("Unsupported profile schema_version; expected 1.")
    for key in ("project", "purpose", "execution", "collaboration", "logging", "extensions"):
        if not isinstance(profile.get(key), dict):
            raise ValueError(f"Profile field {key} must be an object.")
    if not isinstance(profile.get("project_rules"), list):
        raise ValueError("project_rules must be an array.")
    for key in ("checkpoint_minutes", "max_retries"):
        value = profile["execution"].get(key)
        minimum = 1 if key == "checkpoint_minutes" else 0
        if type(value) is not int or value < minimum:
            raise ValueError(f"execution.{key} must be an integer >= {minimum}.")
    for section, key in (("project", "context_files"), ("project", "skills"), ("purpose", "deliverables"),
                         ("purpose", "completion_criteria"), ("purpose", "non_goals"),
                         ("collaboration", "peers"), ("logging", "session_files")):
        if not isinstance(profile[section].get(key), list) or any(
                not isinstance(x, str) for x in profile[section][key]):
            raise ValueError(f"{section}.{key} must be an array of strings.")
    for section, key in (("collaboration", "enabled"), ("logging", "keep_native_sessions"),
                         ("logging", "submission_required")):
        if type(profile[section].get(key)) is not bool:
            raise ValueError(f"{section}.{key} must be true or false.")
    checks = profile["execution"].get("verification")
    if not isinstance(checks, list) or any(
            not isinstance(check, dict) or not isinstance(check.get("name"), str)
            or not isinstance(check.get("command"), str) for check in checks):
        raise ValueError("execution.verification requires name/command objects.")
    if not isinstance(profile["purpose"].get("objective"), str):
        raise ValueError("purpose.objective must be a string.")


def validate_state(state):
    if state.get("schema_version") != 1 or type(state.get("revision")) is not int:
        raise ValueError("Invalid checkpoint schema or revision.")
    if state.get("status") not in STATUSES or state["revision"] < 0:
        raise ValueError("Invalid checkpoint status or revision.")


def source_files():
    files = []
    for path in sorted(SKILL.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError(f"The distributable skill must be self-contained: {path}")
        if path.is_file():
            files.append(path)
    return files


def install_plan(root, hosts, upgrade, changes):
    sources = source_files()
    backup_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    installed = []
    for host in hosts:
        relative = Path(HOSTS[host]) / NAME
        destination = within(root, relative)
        installed.append(relative.as_posix())
        if destination.resolve() == SKILL:
            continue
        for source in sources:
            suffix = source.relative_to(SKILL)
            target = within(root, relative / suffix)
            content = source.read_bytes()
            if target.is_file() and target.read_bytes() != content:
                if not upgrade:
                    raise ValueError(f"Existing skill differs; preserved {target}. Use --upgrade to back it up and replace.")
                backup = within(root, Path(STATE_DIR) / "backups" / backup_id / relative / suffix)
                add_change(changes, backup, target.read_bytes())
            add_change(changes, target, content)
    return installed


def visibility_plan(root, visibility, changes):
    if not shutil.which("git"):
        return False
    result = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"],
                            cwd=root, capture_output=True, text=True, check=False)
    if result.returncode:
        return False
    path = Path(result.stdout.strip())
    path = path if path.is_absolute() else root / path
    if not path.resolve().is_relative_to(root):
        if visibility == "local":
            raise ValueError("This worktree shares Git metadata outside the project. Use --visibility tracked instead.")
        return False
    path = within(root, path.relative_to(root))
    original = path.read_bytes().decode() if path.exists() else ""
    body = None if visibility == "tracked" else "\n".join(
        ("/.long-running-agent/", "/.agents/skills/long-running-agent/",
         "/.claude/skills/long-running-agent/", "/AGENTS.md", "/CLAUDE.md"))
    updated = managed(original, body, "# long-running-agent:begin", "# long-running-agent:end")
    add_change(changes, path, updated.encode())
    return True


def apply_changes(changes):
    # All path/content conflicts are preflighted before the first mutation.
    for path, content in changes.items():
        atomic_write(path, content)
    return len(changes)


def handoff(state, profile):
    return ("\n".join([
        "# Long-running agent handoff", "",
        f"Project: {profile['project']['name']}",
        f"Objective: {profile['purpose']['objective'] or 'Not yet specified'}",
        f"Status: {state['status']}", f"Revision: {state['revision']}",
        f"Last checkpoint: {state.get('updated_at', 'none')}", "",
        "## Last outcome", state.get("summary", ""), "",
        "## Next action", state.get("next_action", ""), "",
        "## Blockers", *["- " + x for x in state.get("blockers", [])], "",
        "## Artifacts", *["- " + x for x in state.get("artifacts", [])], "",
        "state.json is authoritative. Recheck live artifacts before resuming.", ""
    ])).encode()


def setup(args):
    root = project_path(args.project)
    changes = {}
    profile_path = within(root, Path(STATE_DIR) / "project.json")
    profile = read_json(SKILL / "assets/project.json")
    profile["project"]["name"] = root.name
    profile["project"]["context_files"] = [
        name for name in ("AGENTS.md", "CLAUDE.md", "README.md") if (root / name).is_file()]
    if profile_path.exists():
        profile = merge(profile, read_json(profile_path))
    if args.profile:
        profile = merge(profile, read_json(Path(args.profile).expanduser().resolve()))
    validate_profile(profile)
    state_path = within(root, Path(STATE_DIR) / "state.json")
    had_state = state_path.exists()
    if had_state:
        state = read_json(state_path)
        validate_state(state)
    else:
        state = {"schema_version": 1, "revision": 0, "status": "prepared",
                 "summary": "Environment prepared; underlying task not started.",
                 "next_action": "Read the project profile and plan; begin when task execution is requested.",
                 "blockers": [], "artifacts": [], "updated_at": now()}
    installed = install_plan(root, ("codex", "claude"), args.upgrade, changes)
    agents_path, claude_path = within(root, "AGENTS.md"), within(root, "CLAUDE.md")
    agents = agents_path.read_bytes().decode() if agents_path.exists() else ""
    body = (SKILL / "assets/agents-block.md").read_text(encoding="utf-8").replace("{{skill_path}}", installed[0])
    add_change(changes, agents_path, managed(agents, body).encode())
    claude = claude_path.read_bytes().decode() if claude_path.exists() else ""
    outside_claude = managed(claude, None)
    import_line = "" if any(line.strip() == "@AGENTS.md" for line in outside_claude.splitlines()) else "@AGENTS.md\n\n"
    claude_body = import_line + "For long-running work, use the long-running-agent skill and the project checkpoint files named in AGENTS.md."
    add_change(changes, claude_path, managed(claude, claude_body).encode())
    add_change(changes, profile_path, encoded(profile))
    if not state_path.exists():
        add_change(changes, state_path, encoded(state))
    plan = within(root, Path(STATE_DIR) / "plan.md")
    if not plan.exists():
        add_change(changes, plan, (SKILL / "assets/plan.md").read_bytes())
    add_change(changes, within(root, Path(STATE_DIR) / "handoff.md"), handoff(state, profile))
    ignore_path = within(root, Path(STATE_DIR) / ".gitignore")
    previous_ignore = ignore_path.read_bytes().decode() if ignore_path.exists() else ""
    ignore = managed(previous_ignore, "logs/\nexports/\nbackups/\n*.lock\nsession-links.json\nsessions-manifest.json",
                     "# long-running-agent:begin", "# long-running-agent:end")
    add_change(changes, ignore_path, ignore.encode())
    git_exclude = visibility_plan(root, args.visibility, changes)
    count = apply_changes(changes)
    return {"project": str(root), "changed_files": count, "installed_skills": installed,
            "state_preserved": had_state, "status": state["status"],
            "visibility": args.visibility, "git_exclude_updated_or_checked": git_exclude,
            "model_called": False, "project_commands_executed": False}


def install(args):
    root, changes = project_path(args.project), {}
    hosts = tuple(HOSTS) if args.host == "both" else (args.host,)
    installed = install_plan(root, hosts, args.upgrade, changes)
    git_exclude = visibility_plan(root, args.visibility, changes)
    return {"project": str(root), "changed_files": apply_changes(changes),
            "installed_skills": installed, "git_exclude_updated_or_checked": git_exclude,
            "model_called": False}


def inspect(args):
    root = project_path(args.project)
    names = ("AGENTS.md", "CLAUDE.md", "README.md", "README.rst", "pyproject.toml",
             "package.json", "go.mod", "Cargo.toml", "Makefile", "justfile",
             "pom.xml", "build.gradle", "requirements.txt", STATE_DIR + "/project.json")
    candidates = [name for name in names if (root / name).is_file() and not (root / name).is_symlink()]
    hints = [kind for file, kind in (("pyproject.toml", "python"), ("requirements.txt", "python"),
             ("package.json", "node"), ("go.mod", "go"), ("Cargo.toml", "rust"),
             ("pom.xml", "jvm"), ("build.gradle", "jvm")) if file in candidates]
    available_skills = sorted({str(path.relative_to(root)) for base in HOSTS.values()
                               for path in (root / base).glob("*/SKILL.md") if not path.is_symlink()})
    return {"project": str(root), "read_candidates": candidates, "stack_hints": sorted(set(hints)),
            "available_project_skills": available_skills,
            "existing_setup": (root / STATE_DIR / "state.json").is_file(),
            "note": "Read relevant files to derive the profile. Hints are not requirements.",
            "model_called": False, "project_commands_executed": False}


def status(args):
    root = project_path(args.project)
    profile = read_json(within(root, Path(STATE_DIR) / "project.json"))
    state = read_json(within(root, Path(STATE_DIR) / "state.json"))
    validate_profile(profile)
    validate_state(state)
    return {"project": str(root), "objective": profile["purpose"]["objective"], "state": state}


def doctor(args):
    report = status(args)
    root = Path(report["project"])
    files = ["AGENTS.md", "CLAUDE.md", STATE_DIR + "/plan.md", STATE_DIR + "/handoff.md"]
    files += [str(Path(base) / NAME / "SKILL.md") for base in HOSTS.values()]
    missing = [name for name in files if not (root / name).is_file()]
    if missing:
        raise ValueError("Missing setup files: " + ", ".join(missing))
    for name in ("AGENTS.md", "CLAUDE.md"):
        text = (root / name).read_text(encoding="utf-8")
        if (text.count(BEGIN) != 1 or text.count(END) != 1
                or text.index(BEGIN) > text.index(END)):
            raise ValueError(f"Invalid managed section in {name}")
    report.update({"healthy": True, "cli_availability": {
        name: bool(shutil.which(name)) for name in HOSTS}, "authentication_checked": False,
        "model_called": False})
    return report


@contextmanager
def checkpoint_lock(root):
    lock = within(root, Path(STATE_DIR) / "checkpoint.lock")
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ValueError(f"Checkpoint is locked. Inspect the recorded owner before clearing: {lock}")
    try:
        with os.fdopen(descriptor, "w") as stream:
            json.dump({"pid": os.getpid(), "created_at": now()}, stream)
        yield
    finally:
        lock.unlink(missing_ok=True)


def checkpoint(args):
    root = project_path(args.project)
    state_path = within(root, Path(STATE_DIR) / "state.json")
    profile = read_json(within(root, Path(STATE_DIR) / "project.json"))
    validate_profile(profile)
    with checkpoint_lock(root):
        handoff_path = within(root, Path(STATE_DIR) / "handoff.md")
        journal = within(root, Path(STATE_DIR) / "journal.jsonl")
        if journal.exists() and not journal.is_file():
            raise ValueError(f"Expected a regular file: {journal}")
        state = read_json(state_path)
        validate_state(state)
        if args.expected_revision is not None and args.expected_revision != state["revision"]:
            raise ValueError(f"Stale checkpoint writer: expected {args.expected_revision}, current {state['revision']}")
        state.update({"revision": state["revision"] + 1, "summary": args.summary, "updated_at": now()})
        if args.status:
            state["status"] = args.status
        if args.next is not None:
            state["next_action"] = args.next
        if args.artifact is not None:
            state["artifacts"] = list(dict.fromkeys(state.get("artifacts", []) + args.artifact))
        if args.blocker is not None:
            state["blockers"] = args.blocker
        changes = {}
        add_change(changes, state_path, encoded(state))
        add_change(changes, handoff_path, handoff(state, profile))
        apply_changes(changes)
        with journal.open("ab") as stream:
            stream.write(json.dumps(state, ensure_ascii=False).encode() + b"\n")
    return {"project": str(root), "state": state}


def bundle(args):
    root = project_path(args.project)
    profile = read_json(within(root, Path(STATE_DIR) / "project.json"))
    validate_profile(profile)
    selected = args.session_file or profile["logging"]["session_files"]
    from session_logs import inventory, registry
    indexed = registry(root)
    native = inventory(root) if indexed["roots"] or indexed["calls"] else None
    if native and not native["complete"] and not getattr(args, "allow_incomplete", False):
        raise ValueError("Native session inventory is incomplete. Inspect .long-running-agent/sessions-manifest.json.")
    if not selected and not native:
        raise ValueError("Select actual native conversation files; checkpoint/peer summaries are insufficient.")
    sources = []
    verified_hashes = {item["path"]: item.get("verified_sha256") for item in native["files"]} if native else {}
    if native:
        sources.extend((Path(item["path"]), item["member"]) for item in native["files"])
    for index, name in enumerate(selected or []):
        source = Path(name).expanduser()
        source = source if source.is_absolute() else root / source
        if source.is_symlink() or not source.is_file() or not source.stat().st_size:
            raise ValueError(f"Expected a nonempty original session file: {source}")
        sources.append((source.resolve(), f"sessions/{index + 1:02d}/{source.name}"))
    logs = within(root, Path(STATE_DIR) / "logs")
    if getattr(args, "include_peer_traces", False) and logs.is_dir():
        for source in sorted(logs.rglob("*")):
            if source.is_symlink():
                raise ValueError(f"Refusing a log symlink: {source}")
            if source.is_file():
                sources.append((source, "peer-traces/" + source.relative_to(logs).as_posix()))
    folder = within(root, Path(STATE_DIR) / "exports")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("native-sessions-" + uuid.uuid4().hex + ".zip")
    manifest = {"created_at": now(), "completeness": "caller must verify every used session/subagent",
                "selection_mode": "verified_native_graph" if native else "explicit_manual_files",
                "native_inventory": native, "files": []}
    if native and selected:
        manifest["selection_mode"] = "native_graph_with_explicit_manual_files"
    if native and not native["complete"]:
        manifest["selection_mode"] = "incomplete_native_graph_explicitly_allowed"
    sources = list({str(path.resolve()): (path, member) for path, member in sources}.values())
    if not sources:
        raise ValueError("No native original files are available to export.")
    try:
        with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as archive:
            os.chmod(target, 0o600)
            for source, member in sources:
                before = source.stat()
                data = source.read_bytes()
                content_hash = hashlib.sha256(data).hexdigest()
                expected_hash = verified_hashes.get(str(source.resolve()))
                if expected_hash and content_hash != expected_hash:
                    raise ValueError("A native transcript changed after verification; finish the session and retry.")
                after = source.stat()
                if (before.st_ino, before.st_size, before.st_mtime_ns) != (
                        after.st_ino, after.st_size, after.st_mtime_ns):
                    raise ValueError("A native transcript changed during export. Finish the session and retry.")
                archive.writestr(member, data)
                manifest["files"].append({"source": str(source), "member": member,
                                          "sha256": content_hash, "bytes": len(data),
                                          "kind": "supplemental_trace" if member.startswith("peer-traces/") else "original"})
            archive.writestr("manifest.json", encoded(manifest))
        with zipfile.ZipFile(target) as archive:
            if archive.testzip():
                raise ValueError("ZIP integrity check failed.")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {"zip": str(target), "original_files": sum(not member.startswith("peer-traces/") for _, member in sources),
            "supplemental_files": sum(member.startswith("peer-traces/") for _, member in sources), "uploaded": False,
            "native_graph_verified": bool(native and native["complete"]),
            "all_used_sessions_must_be_checked": True}


def session_register(args):
    from session_logs import register
    root = project_path(args.project)
    # Require an initialized project before recording locators.
    validate_profile(read_json(within(root, Path(STATE_DIR) / "project.json")))
    return {"registered": register(root, args.provider, args.session_id, args.native_file),
            "native_files_modified": False, "model_called": False}


def sessions(args):
    from session_logs import inventory
    root = project_path(args.project)
    validate_profile(read_json(within(root, Path(STATE_DIR) / "project.json")))
    return inventory(root)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name, function in (("inspect", inspect), ("install", install), ("setup", setup),
                           ("doctor", doctor), ("status", status), ("checkpoint", checkpoint),
                           ("bundle", bundle), ("session-register", session_register),
                           ("sessions", sessions)):
        command = sub.add_parser(name)
        command.add_argument("--project", required=True)
        command.set_defaults(function=function)
        if name in ("install", "setup"):
            command.add_argument("--upgrade", action="store_true")
            command.add_argument("--visibility", choices=("local", "tracked"), default="local")
        if name == "install":
            command.add_argument("--host", choices=("both", "codex", "claude"), default="both")
        if name == "setup":
            command.add_argument("--profile")
        if name == "checkpoint":
            command.add_argument("--status", choices=STATUSES)
            command.add_argument("--summary", required=True)
            command.add_argument("--next")
            command.add_argument("--artifact", action="append")
            command.add_argument("--blocker", action="append")
            command.add_argument("--expected-revision", type=int)
        if name == "bundle":
            command.add_argument("--session-file", action="append")
            command.add_argument("--allow-incomplete", action="store_true")
            command.add_argument("--include-peer-traces", action="store_true")
        if name == "session-register":
            command.add_argument("--provider", choices=("codex", "claude"), required=True)
            command.add_argument("--session-id")
            command.add_argument("--native-file")
        if name == "sessions":
            command.add_argument("--require-complete", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = args.function(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.action == "sessions" and args.require_complete and not result["complete"]:
            return 2
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

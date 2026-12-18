#!/usr/bin/env python3
"""Local-only allowlisted dotfile planning and export."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

ALLOWED = (
    ".zshrc",
    ".config/starship.toml",
    ".config/oh-my-posh/theme.omp.json",
    "Documents/PowerShell/Microsoft.PowerShell_profile.ps1",
)
MAX_BYTES = 256 * 1024
# Conservative guardrails, not a proof that a file contains no secrets.
SECRET = re.compile(
    r"-----BEGIN[^\r\n]*PRIVATE KEY-----|"
    r"(?i:(?:TOKEN|SECRET|API[_-]?KEY|PASSWORD|PASSWD|PASSPHRASE|CREDENTIAL)"
    r"[A-Z0-9_-]*\s*(?:=|:)\s*['\"]?(?![\s'\"$])\S)|"
    r"(?i:https?://[^\s/@:]+:[^\s/@]+@)|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})\b"
)

def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()

def read_allowed(root, relative):
    current = root
    parts = PurePosixPath(relative).parts
    for part in parts:
        current = current / part
        if linked(current):
            raise ValueError("symbolic link or junction")
    meta = current.stat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_nlink > 1:
        raise ValueError("not a regular single-link file")
    if meta.st_size > MAX_BYTES:
        raise ValueError("file exceeds size limit")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(current, flags)
    with os.fdopen(fd, "rb") as handle:
        opened = os.fstat(handle.fileno())
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink > 1 or not os.path.samestat(meta, opened):
            raise ValueError("source changed")
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("file exceeds size limit")
    body = raw.decode("utf-8-sig")
    if "\x00" in body or SECRET.search(body):
        raise ValueError("potential credential or unsupported file")
    return raw

def select(root, requested):
    records, approved = [], {}
    for relative in dict.fromkeys(requested or ALLOWED):
        if relative not in ALLOWED:
            records.append({"path": "<not allowlisted>", "status": "blocked", "reason": "unsupported path"})
            continue
        try:
            approved[relative] = read_allowed(root, relative)
        except FileNotFoundError:
            records.append({"path": relative, "status": "missing"})
        except UnicodeError:
            records.append({"path": relative, "status": "blocked", "reason": "expected UTF-8 text"})
        except ValueError as error:
            records.append({"path": relative, "status": "blocked", "reason": str(error)})
        except OSError:
            records.append({"path": relative, "status": "blocked", "reason": "file inaccessible"})
        else:
            records.append({"path": relative, "status": "ready", "bytes": len(approved[relative])})
    return records, approved

def export(root, destination, approved):
    # Refuse existing destinations and any writes to application profile locations.
    destination = destination.absolute()
    parent = destination.parent.resolve(strict=True)
    target = parent / destination.name
    for protected in ALLOWED:
        protected_path = root / protected
        if target == protected_path or protected_path in target.parents or target in protected_path.parents:
            raise ValueError("destination overlaps source profile")
    if destination.name in {"", ".", ".."}:
        raise ValueError("destination must be a new directory")
    target.mkdir(mode=0o700, exist_ok=False)
    created = []
    try:
        for relative, raw in approved.items():
            path = target.joinpath(*PurePosixPath(relative).parts)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as handle:
                created.append(path)
                handle.write(raw)
    except OSError:
        # Never recursively delete user directories; remove only copies from this run.
        for path in created:
            path.unlink(missing_ok=True)
        raise

def source_root(path):
    if linked(path):
        raise ValueError("source root may not be a link or junction")
    root = path.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("source root must be a directory")
    return root


def drift(source, baseline, requested):
    """Compare only allowlisted bytes; report labels, not content or fingerprints."""
    left, left_bytes = select(source, requested)
    right, right_bytes = select(baseline, requested)
    changes = []
    for local, reference in zip(left, right):
        path = local["path"]
        states = local["status"], reference["status"]
        if "blocked" in states:
            status = "blocked"
        elif states == ("missing", "missing"):
            status = "missing_both"
        elif states[0] == "missing":
            status = "missing_local"
        elif states[1] == "missing":
            status = "local_only"
        else:
            status = "same" if left_bytes[path] == right_bytes[path] else "changed"
        changes.append({"path": path, "status": status, "local": states[0], "baseline": states[1]})
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "export", "drift"])
    parser.add_argument("--source", type=Path, default=Path.home())
    parser.add_argument("--file", action="append", choices=ALLOWED, help="select one allowlisted path; may repeat")
    parser.add_argument("--out", type=Path, help="new local directory, required for export")
    parser.add_argument("--against", type=Path, help="trusted local baseline directory, required for drift")
    args = parser.parse_args()
    if (args.action == "export") != (args.out is not None):
        parser.error("--out is required for export and not accepted for plan")
    if (args.action == "drift") != (args.against is not None):
        parser.error("--against is required for drift and not accepted for plan/export")
    try:
        root = source_root(args.source)
        if args.action == "drift":
            changes = drift(root, source_root(args.against), args.file)
            blocked = any(row["status"] == "blocked" for row in changes)
            print(json.dumps({"schema_version": 1, "action": "drift", "files": changes}, indent=2))
            return 2 if blocked else 0
        records, approved = select(root, args.file)
        blocked = any(row["status"] == "blocked" for row in records)
        exported = False
        if args.action == "export" and approved and not blocked:
            export(root, args.out, approved)
            exported = True
        print(json.dumps({"schema_version": 1, "action": args.action, "files": records, "exported": exported}, indent=2))
        return 2 if blocked or (args.action == "export" and not exported) else 0
    except (ValueError, OSError) as error:
        print("DotfileBento: " + (str(error) if isinstance(error, ValueError) else "local path inaccessible or already exists"), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())

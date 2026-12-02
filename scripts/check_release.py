"""Inspect every staged path and each reachable revision without printing matched values."""

import re
import subprocess
import sys
from pathlib import PurePosixPath


def git(*args):
    return subprocess.check_output(["git", *args])


bad_dirs = {
    ".venv",
    "venv",
    "env",
    "node_modules",
    "dist",
    "uploads",
    ".runtime",
    "logs",
    "backups",
    "__pycache__",
    ".migration-backups",
    ".gradle",
    "build",
}
secret = re.compile(
    rb"(?:sk-[a-zA-Z0-9_-]{18,}|gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)
local_path = re.compile(rb"[A-Za-z]:[\\/]Users[\\/](?!Public[\\/])", re.I)
seen = set()
issues = set()


def inspect(path, blob):
    filename = PurePosixPath(path)
    name = filename.name.lower()
    if (
        set(filename.parts) & bad_dirs
        or (name.startswith(".env") and name != ".env.example")
        or re.search(
            r"\.(?:db|sqlite3?)(?:-wal|-shm|-journal)?$|\.(?:log|jks|keystore|pfx|pem|key|apk)$",
            name,
        )
    ):
        issues.add((path, "blocked file"))
    if (path, blob) in seen:
        return
    seen.add((path, blob))
    data = git("cat-file", "blob", blob)
    if secret.search(data) or (b"\x00" not in data and local_path.search(data)):
        issues.add((path, "credential or personal filesystem path"))
    if name == ".env.example" and re.search(
        rb"(?m)^[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|AUTH_CODE)=[^\s#]+", data
    ):
        issues.add((path, "credential in template"))


def parse(records):
    for row in records.split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            parts = meta.split()
            blob = parts[2] if parts[1] == b"blob" else parts[1]
            inspect(path.decode("utf8"), blob.decode("ascii"))


parse(git("ls-files", "-s", "-z"))
commits = git("rev-list", "HEAD").decode().split()
for ref in commits:
    parse(git("ls-tree", "-rz", ref))
for path, reason in sorted(issues):
    print(reason, path)
print(
    f"Checked {len(commits)} commits and the index, {len(seen)} path/blob pairs, {len(issues)} findings."
)
sys.exit(bool(issues))

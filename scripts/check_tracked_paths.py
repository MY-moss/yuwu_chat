"""Reject known local runtime paths from a Git index, without opening any files."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_JSON = {
    "feedback.json", "rpg_sessions.json", "usage_log.json",
    "world_ratings.json", "world_submissions.json",
}
SEEDS = {"agents.json", "worldbooks.json"}


def classify(path):
    parts = path.casefold().split("/")
    name = parts[-1]
    if parts[0] in {"release", "build", "dist"} or "instance" in parts[:-1]:
        return "generated directory"
    if name == ".env" or name.startswith(".env.") or name.endswith(".secret_key"):
        return "environment or secret file"
    if re.search(r"\.(db|sqlite3?)(?:$|[-.])", name):
        return "database or sidecar"
    if re.search(r"\.log(?:$|\.)", name):
        return "log"
    if name.endswith((".bak", ".exe")) or ".exe." in name:
        return "binary or backup"
    if name.startswith(".tavern-tmp-"):
        return "temporary runtime data"
    if name in RUNTIME_JSON or any(name.startswith(n + ".") for n in RUNTIME_JSON):
        return "runtime JSON"
    if name in SEEDS and path != "src/backend/" + name:
        return "duplicate seed or local export"
    return None


def audit(repo):
    # Resolve the top level first: git ls-files without this can omit parent folders.
    top = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "--show-toplevel"])
    root = os.fsdecode(top.rstrip(b"\r\n"))
    tracked = subprocess.check_output(["git", "-C", root, "ls-files", "--cached", "-z"])
    matches = []
    for raw in tracked.split(b"\0"):
        if raw:
            path = os.fsdecode(raw)
            category = classify(path)
            if category:
                matches.append((path, category))
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show-paths", action="store_true", help="for private local review only")
    args = parser.parse_args()
    try:
        matches = audit(ROOT)
    except (OSError, subprocess.CalledProcessError):
        print("Unable to inspect Git index. Run inside a Git checkout with Git installed.", file=sys.stderr)
        return 2
    for category, count in sorted(Counter(c for _, c in matches).items()):
        print(f"{category}: {count}", file=sys.stderr)
    if args.show_paths:
        for path, _ in matches:
            print(json.dumps(path, ensure_ascii=True), file=sys.stderr)
    if matches:
        print("Blocked known runtime paths. Inspect privately with --show-paths.", file=sys.stderr)
        return 1
    print("No known runtime paths in Git index.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

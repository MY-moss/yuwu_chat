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


# This archive branch keeps the original runnable release mirror.
# Explicitly grandfather its public files; all other additions in release/ are blocked.
LEGACY_RELEASE_INPUTS = set("""
release/CHANGELOG.json
release/agents.json
release/app.py
release/blueprints/__init__.py
release/blueprints/admin.py
release/blueprints/auth.py
release/blueprints/chat.py
release/blueprints/feedback.py
release/blueprints/rpg.py
release/config.py
release/models.py
release/requirements.txt
release/rpg_format.txt
release/start.bat
release/start.ps1
release/state.py
release/static/admin.js
release/static/agent-ui.js
release/static/api.js
release/static/app.js
release/static/auth.js
release/static/chat.js
release/static/exchange.js
release/static/feedback.css
release/static/feedback.js
release/static/icons/icon-192.png
release/static/icons/icon-512.png
release/static/manifest.json
release/static/personal-api.js
release/static/renderer.js
release/static/reward_qrcode.png
release/static/rpg.js
release/static/state.js
release/static/style.css
release/static/sw.js
release/static/three-bg.js
release/static/three-card.js
release/static/three-config.js
release/static/utils.js
release/static/world-ui.js
release/templates/dashboard.html
release/templates/error.html
release/templates/feedback.html
release/templates/index.html
release/templates/spectate.html
release/utils/__init__.py
release/utils/ai_service.py
release/utils/json_io.py
release/utils/security.py
release/version.json
release/worldbooks.json
""".split())


def classify(path):
    if path in LEGACY_RELEASE_INPUTS:
        return None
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
    # Only compare index object names. Never open either seed or its staged blob.
    for name in sorted(SEEDS):
        original, mirror = "src/backend/" + name, "release/" + name
        output = subprocess.check_output(["git", "-C", root, "ls-files", "--stage", "-z", "--", original, mirror])
        ids = {}
        for row in output.split(b"\0"):
            if row:
                meta, item = row.split(b"\t", 1)
                ids[os.fsdecode(item)] = meta.split()[1]
        if mirror in ids and ids[mirror] != ids.get(original):
            matches.append((mirror, "seed mirror differs from public source"))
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

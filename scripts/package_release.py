"""Build a reproducible source archive from a strict list of shipped assets."""
from pathlib import Path, PurePosixPath
import argparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BACKEND = PurePosixPath("src/backend")
ASSETS = (
    "agents.json worldbooks.json rpg_format.txt version.json CHANGELOG.json "
    "templates/dashboard.html templates/error.html templates/feedback.html "
    "templates/index.html templates/spectate.html "
    "static/admin.js static/agent-ui.js static/api.js static/app.js static/auth.js "
    "static/chat.js static/exchange.js static/feedback.css static/feedback.js "
    "static/icons/icon-192.png static/icons/icon-512.png static/manifest.json "
    "static/personal-api.js static/renderer.js static/reward_qrcode.png "
    "static/rpg.js static/state.js static/style.css static/sw.js static/three-bg.js "
    "static/three-card.js static/three-config.js static/utils.js static/world-ui.js"
).split()
CODE = (
    "app.py config.py models.py state.py requirements.txt requirements.in "
    "blueprints/__init__.py blueprints/admin.py blueprints/auth.py blueprints/chat.py "
    "blueprints/feedback.py blueprints/rpg.py utils/__init__.py utils/ai_service.py "
    "utils/json_io.py utils/security.py"
).split()
FILES = ["LICENSE", "README.md", "启动.bat", "scripts/package_release.py", "scripts/test_rpg.py",
         "scripts/build.bat", "tests/test_offline.py", "tests/test_package.py",
         "scripts/check_tracked_paths.py", "scripts/smoke_source_zip.py",
         "tests/test_tracked_paths.py", "CONTRIBUTING.md"] + [
    str(BACKEND / name) for name in CODE + ASSETS
]


def build_source(output):
    """Create a new archive; refuse overwrites, links and files outside the project."""
    output.parent.mkdir(parents=True, exist_ok=True)
    sources = []
    for name in sorted(FILES):
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or non-regular release input: {name}")
        sources.append((name, path))
    with zipfile.ZipFile(output, "x") as archive:
        for name, path in sources:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)


def stage_assets(output):
    """Stage only non-secret runtime resources next to a new Windows executable."""
    from shutil import copyfile
    output.mkdir(parents=True, exist_ok=False)
    for name in ASSETS:
        src = ROOT / BACKEND / name
        if src.resolve() != src or not src.is_file():
            raise ValueError(f"Missing or non-regular release input: {name}")
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        copyfile(src, dest)
    copyfile(ROOT / "LICENSE", output / "LICENSE")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .zip path, or a new directory with --stage-assets")
    parser.add_argument("--stage-assets", action="store_true")
    args = parser.parse_args()
    (stage_assets if args.stage_assets else build_source)(args.output)

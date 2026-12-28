"""Smoke-test a source ZIP produced by package_release.py in an isolated profile."""
from pathlib import Path
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
import zipfile

from package_release import FILES


def smoke(archive_path):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        source, profile = work / "source", work / "profile"
        with zipfile.ZipFile(archive_path) as archive:
            if sorted(archive.namelist()) != sorted(FILES):
                raise RuntimeError("Archive does not match source manifest")
            archive.extractall(source)

        version = json.loads((source / "src/backend/version.json").read_text(encoding="utf-8-sig"))
        nums = [version[k] for k in ("major", "minor", "patch")]
        if version.get("build", 0):
            nums.append(version["build"])
        expected = "v" + ".".join(map(str, nums))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        env = {**os.environ, "HOST": "127.0.0.1", "PORT": str(port),
               "TAVERN_DATA_DIR": str(profile), "ADMIN_PASSWORD": secrets.token_urlsafe(32),
               "SECRET_KEY": secrets.token_urlsafe(32), "AI_API_KEY": "",
               "FLASK_DEBUG": "0", "PYTHONIOENCODING": "utf-8"}
        opener = build_opener(ProxyHandler({}))
        proc = subprocess.Popen([sys.executable, str(source / "src/backend/app.py")], cwd=source,
                                env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 35
            while True:
                if proc.poll() is not None:
                    raise RuntimeError(f"Server exited before health check ({proc.returncode})")
                try:
                    with opener.open(base + "/version", timeout=2) as response:
                        if response.status != 200 or json.load(response)["version"] != expected:
                            raise RuntimeError("Version endpoint returned unexpected metadata")
                    break
                except URLError:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Server startup timed out") from None
                    time.sleep(.25)
            for path, kind in (("/", "text/html"), ("/static/app.js", "javascript")):
                with opener.open(base + path, timeout=5) as response:
                    if response.status != 200 or kind not in response.headers["Content-Type"] or not response.read(1):
                        raise RuntimeError(f"Unexpected response for {path}")
            if not (profile / "instance/tavern.db").is_file() or (source / "src/backend/instance/tavern.db").exists():
                raise RuntimeError("Fresh profile was not isolated from the package")
            print("Extracted source ZIP: HTTP 200 /version, /, /static/app.js; isolated database verified.")
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    smoke(Path(sys.argv[1]))

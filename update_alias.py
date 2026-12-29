#!/usr/bin/env python3
"""Publish a verified, currently live job-board tunnel to the stable GitHub Pages entry."""

import argparse
import base64
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
PAGES = "https://worldbeater2.github.io/current.json"
REPO = "worldbeater2/worldbeater2.github.io"
HOST = re.compile(r"(?:[a-z0-9-]+\.app\.lhr\.life|[a-z0-9-]+\.trycloudflare\.com|[a-z0-9-]+\.(?:free\.pinggy\.net|run\.pinggy-free\.link))\Z")


def get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "legaltech-board-link-check/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=HERE, text=True).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Live HTTPS tunnel URL; never a guessed or stale hostname")
    args = parser.parse_args()
    u = urlparse(args.url)
    if u.scheme != "https" or u.path not in ("", "/") or not HOST.fullmatch(u.hostname or ""):
        parser.error("Expected the root HTTPS URL of a supported tunnel")
    url = f"https://{u.hostname}"
    health = get_json(url + "/api/health")
    if health.get("ok") is not True or health.get("indexed") is not True:
        raise SystemExit("The tunnel does not serve a ready job board; URL not changed")
    current_file = HERE / "current.json"
    old = json.loads(current_file.read_text())["url"]
    if old != url:
        if git("status", "--porcelain", "--", "current.json"):
            raise SystemExit("Uncommitted current.json changes; refusing to overwrite")
        git("pull", "--ff-only", "origin", "main")
        old = json.loads(current_file.read_text())["url"]
        if old != url:
            current_file.write_text(json.dumps({"url": url}, separators=(",", ":")) + "\n")
            git("add", "current.json")
            git("commit", "-m", "Update live job-board tunnel link")
            git("push", "origin", "main")
            raw = subprocess.check_output(
                ["gh", "api", f"repos/{REPO}/contents/current.json", "--jq", ".content"],
                cwd=HERE,
                text=True,
            )
            remote = json.loads(base64.b64decode(raw))["url"]
            if remote != url:
                raise SystemExit("GitHub repo readback disagrees with the requested URL")
    for _ in range(20):
        try:
            published = get_json(PAGES + "?t=" + str(time.time_ns()))["url"]
            if published == url:
                print(f"Live board verified; stable entry {PAGES.removesuffix('current.json')} points to {url}")
                return
        except (OSError, KeyError, ValueError):
            pass
        time.sleep(3)
    raise SystemExit("Repo updated, but GitHub Pages has not served the new target yet")


if __name__ == "__main__":
    main()

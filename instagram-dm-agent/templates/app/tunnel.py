import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def find_url(lines):
    for line in lines:
        match = URL.search(line)
        if match:
            return match.group(0)
    raise ValueError("tunnel URL missing")


def register(client, cfg, url):
    app_id = cfg["APP_ID"]
    if not app_id.isdecimal() or cfg["VERSION"] != "v27.0":
        raise ValueError("app config")
    auth = {"Authorization": f"Bearer {app_id}|{cfg['APP_SECRET']}"}
    root = f"https://graph.facebook.com/{cfg['VERSION']}/{app_id}/subscriptions"
    callback = url.rstrip("/") + "/webhook"
    client.post(
        root,
        headers=auth,
        data={
            "object": "instagram",
            "fields": "messages",
            "callback_url": callback,
            "verify_token": cfg["VERIFY_TOKEN"],
            "include_values": "true",
        },
    ).raise_for_status()
    rows = client.get(root, headers=auth).raise_for_status().json().get("data", [])
    match = next((r for r in rows if r.get("object") == "instagram"), None)
    fields = {f.get("name") for f in (match or {}).get("fields", [])}
    if (
        not match
        or match.get("callback_url") != callback
        or not match.get("active")
        or "messages" not in fields
    ):
        raise ValueError("subscription not active")


def main():
    cfg = dotenv_values(Path.cwd() / ".env", interpolate=False)
    for key in ("APP_ID", "APP_SECRET", "VERIFY_TOKEN", "VERSION"):
        if not cfg.get(key):
            sys.exit(f"missing {key}")
    binary = (
        os.environ.get("CLOUDFLARED")
        or shutil.which("cloudflared")
        or "/usr/local/bin/cloudflared"
    )
    if not Path(binary).is_file():
        sys.exit("cloudflared missing")
    local = "http://127.0.0.1:" + (cfg.get("PORT") or "8766")
    client = httpx.Client(timeout=20, trust_env=False)
    for _ in range(30):
        try:
            if client.get(local + "/health", timeout=2).is_success:
                break
        except httpx.HTTPError:
            pass
        time.sleep(1)
    else:
        sys.exit("backend is not ready")
    proc = subprocess.Popen(
        [
            binary,
            "tunnel",
            "--no-autoupdate",
            "--protocol",
            "http2",
            "--url",
            local,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    lines = queue.Queue()

    def read():
        try:
            for line in proc.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    url = None
    registered = False
    retry = 0.0
    try:
        while True:
            try:
                line = lines.get(timeout=1)
            except queue.Empty:
                line = ""
            if line is None:
                print("cloudflared exited", proc.returncode, flush=True)
                return proc.returncode or 1
            if url is None and line:
                match = URL.search(line)
                if match:
                    url = match.group(0)
            if url and not registered and time.monotonic() >= retry:
                try:
                    register(client, cfg, url)
                except (httpx.HTTPError, ValueError, KeyError) as e:
                    print("webhook update failed:", type(e).__name__, flush=True)
                    retry = time.monotonic() + 10
                else:
                    registered = True
                    print("webhook ready:", url + "/webhook", flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())

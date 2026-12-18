"""Vision probe: proves the configured AI endpoint actually sees video frames.

Run from the app directory (the copy of templates/app with a filled .env):
    .venv/bin/python <skill-dir>/scripts/probe_vision.py   # reads BASE_URL/API_KEY/MODEL
Expected answer mentions: yellow background, blue square.
A model that answers without "blue" / "square" is NOT receiving frames.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
import imageio_ffmpeg
from dotenv import dotenv_values

sys.path.insert(0, str(Path.cwd()))
from live import Agent
from media import decode

cfg = dotenv_values(".env", interpolate=False)
for key in ("BASE_URL", "API_KEY", "MODEL"):
    if not cfg.get(key):
        sys.exit(f"missing {key} in .env")
with tempfile.TemporaryDirectory() as d, httpx.Client(timeout=90) as c:
    p = Path(d) / "probe.mp4"
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=yellow:s=320x320:d=4,drawbox=x=80:y=80:w=160:h=160:color=blue:t=fill",
            "-c:v",
            "libx264",
            str(p),
        ],
        check=True,
    )
    frames, _ = decode(p)
    print("frames:", len(frames))
    answer = Agent(dict(cfg), c).answer(
        "배경색과 가운데 도형의 색과 모양만 짧게 말해줘.", "", frames
    )
    print("answer:", answer)
    ok = ("파란" in answer or "blue" in answer.lower()) and len(frames) >= 1
    print("VISION_OK" if ok else "VISION_FAILED")
    sys.exit(0 if ok else 1)

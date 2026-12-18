import base64
import subprocess
import tempfile
from pathlib import Path

import httpx
import imageio_ffmpeg


def allowed(url):
    u = httpx.URL(url)
    return (
        u.scheme == "https"
        and not u.userinfo
        and not u.port
        and u.host.endswith((".fbcdn.net", ".cdninstagram.com", ".fbsbx.com"))
    )


def decode(p):
    d = p.parent
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mov,image2,jpeg_pipe,png_pipe,webp_pipe",
        "-i",
        str(p),
    ]

    def execute(args):
        return subprocess.run(
            cmd + args, timeout=35, stderr=subprocess.DEVNULL
        ).returncode

    scale = "scale=640:640:force_original_aspect_ratio=decrease"
    with tempfile.TemporaryDirectory(dir=d) as td:
        td = Path(td)
        pattern = str(td / "%03d.jpg")
        execute(
            [
                "-vf",
                "select=eq(n\\,0)+gte(t-prev_selected_t\\,3)," + scale,
                "-fps_mode",
                "vfr",
                "-frames:v",
                "20",
                pattern,
            ]
        )
        frames = [
            base64.b64encode(f.read_bytes()).decode() for f in sorted(td.glob("*.jpg"))
        ]
        audio = td / "audio.mp3"
        ok = execute(["-vn", "-t", "120", "-ac", "1", "-ar", "16000", str(audio)]) == 0
        return frames, audio.read_bytes() if ok else b""


def fetch(url):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "clip"
        for _ in range(4):
            if not allowed(url):
                return [], b""
            with httpx.stream("GET", url, timeout=15, trust_env=False) as r:
                if r.is_redirect:
                    url = str(r.url.join(r.headers["location"]))
                    continue
                r.raise_for_status()
                print("media type:", r.headers.get("content-type"), flush=True)
                with p.open("wb") as f:
                    for chunk in r.iter_raw(65536):
                        if f.tell() + len(chunk) > 50000000:
                            raise ValueError("size")
                        f.write(chunk)
                    print("media bytes:", f.tell(), flush=True)
            return decode(p)
    return [], b""

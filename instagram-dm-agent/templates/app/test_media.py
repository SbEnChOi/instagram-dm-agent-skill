import subprocess
import tempfile
import unittest
from pathlib import Path

import imageio_ffmpeg


class TestMedia(unittest.TestCase):
    def test_mp4(self):
        import media

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.mp4"
            subprocess.run(
                [
                    imageio_ffmpeg.get_ffmpeg_exe(),
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=size=160x240:duration=4",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=duration=4",
                    "-c:v",
                    "libx264",
                    str(p),
                ],
                check=True,
            )
            frames, audio = media.decode(p)
            self.assertGreaterEqual(len(frames), 2)
            self.assertTrue(frames[0].startswith("/9j/"))
            self.assertGreater(len(audio), 1000)

    def test_url(self):
        import media

        for u in [
            "https://127.0.0.1",
            "https://www.instagram.com/reel/a",
            "https://evilfbcdn.net/",
            "https://a.fbcdn.net@evil.com/",
        ]:
            self.assertFalse(media.allowed(u))
        self.assertTrue(
            media.allowed("https://lookaside.fbsbx.com/ig_messaging_cdn/?asset_id=123")
        )

import json
import unittest

import httpx


class Live(unittest.TestCase):
    def test_unified(self):
        import live

        def handle(req):
            self.assertEqual(req.url.host, "graph.facebook.com")
            self.assertEqual(req.url.path, "/v27.0/42/messages")
            return httpx.Response(200, json={"message_id": "ok"})

        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            cfg = {
                "LOGIN": "unified",
                "VERSION": "v27.0",
                "BOT_ID": "42",
                "ACCESS_TOKEN": "test",
                "OWNER_ID": "1",
            }
            self.assertEqual(live.Agent(cfg, client).send("test"), "ok")

    def test_account(self):
        import live

        def handle(req):
            if req.url.host == "graph.instagram.com":
                return httpx.Response(200, json={"username": "other", "user_id": "99"})
            self.assertEqual(req.url.path, "/v27.0/me/assigned_instagram_accounts")
            return httpx.Response(
                200, json={"data": [{"username": "my_bot", "id": "42"}]}
            )

        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            self.assertEqual(live.resolve(client, "token", "unified", "my_bot"), "42")
            with self.assertRaises(ValueError):
                live.resolve(client, "token", "instagram", "my_bot")

    def test_local_setup(self):
        import tempfile
        from pathlib import Path

        from dotenv import dotenv_values

        import live

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / ".env"
            p.write_text("VERIFY_TOKEN=test\nBOT_USERNAME=my_bot\n")
            with httpx.Client(
                transport=httpx.MockTransport(
                    lambda r: httpx.Response(
                        200, json={"username": "my_bot", "user_id": "123"}
                    )
                )
            ) as client:
                live.configure(client, p, "a" * 32, "IG" + ("x" * 90))
                result = dotenv_values(p)
                self.assertEqual(result["BOT_ID"], "123")
                self.assertEqual(result["VERIFY_TOKEN"], "test")
                self.assertEqual(result["LOGIN"], "instagram")

    def test_contract(self):
        import live

        def handle(req):
            body = json.loads(req.content)
            if req.url.host == "graph.instagram.com":
                self.assertEqual(body["recipient"]["id"], "owner")
                self.assertEqual(req.headers["authorization"], "Bearer meta")
                return httpx.Response(200, json={"message_id": "out"})
            self.assertEqual(req.headers["authorization"], "Bearer ai")
            self.assertIn("image_url", str(body["messages"]))
            return httpx.Response(
                200, json={"choices": [{"message": {"content": "ok"}}]}
            )

        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            a = live.Agent(
                {
                    "BASE_URL": "https://test.invalid/v1",
                    "API_KEY": "ai",
                    "MODEL": "v",
                    "ACCESS_TOKEN": "meta",
                    "BOT_ID": "1",
                    "OWNER_ID": "owner",
                    "VERSION": "v25.0",
                },
                client,
            )
            self.assertEqual(a.send(a.answer("q", "c", ["abc"])), "out")

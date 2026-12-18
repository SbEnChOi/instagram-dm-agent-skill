import unittest

import httpx


class Tunnel(unittest.TestCase):
    def test_register(self):
        import tunnel

        def handle(req):
            if req.method == "POST":
                assert req.url.path == "/v27.0/123/subscriptions"
                assert req.headers["authorization"] == "Bearer 123|secret"
                body = dict(httpx.QueryParams(req.content.decode()))
                if body.get("verify_token") != "verify":
                    return httpx.Response(403)
                assert body == {
                    "object": "instagram",
                    "fields": "messages",
                    "callback_url": "https://x.trycloudflare.com/webhook",
                    "verify_token": "verify",
                    "include_values": "true",
                }
                return httpx.Response(200, json={"success": True})
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "object": "instagram",
                            "callback_url": "https://x.trycloudflare.com/webhook",
                            "active": True,
                            "fields": [{"name": "messages"}],
                        }
                    ]
                },
            )

        cfg = {
            "APP_ID": "123",
            "VERSION": "v27.0",
            "APP_SECRET": "secret",
            "VERIFY_TOKEN": "verify",
        }
        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            tunnel.register(client, cfg, "https://x.trycloudflare.com")
            self.assertEqual(
                tunnel.find_url(["banner", "https://x.trycloudflare.com"]),
                "https://x.trycloudflare.com",
            )
            with self.assertRaises(httpx.HTTPStatusError):
                tunnel.register(
                    client,
                    dict(cfg, VERIFY_TOKEN="wrong"),
                    "https://x.trycloudflare.com",
                )

    def test_reject(self):
        import tunnel

        self.assertRaises(ValueError, tunnel.find_url, ["https://example.com"])

import hmac
import json
import tempfile
import unittest

from fastapi.testclient import TestClient


class Test(unittest.TestCase):
    def setUp(self):
        import bot

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sent = []
        self.calls = []

        def answer(question, context, images):
            self.calls.append((question, context))
            return "answer" + str(len(self.calls))

        def send(text):
            self.sent.append(text)
            return "out" + str(len(self.sent))

        self.app = bot.create(
            dict(APP_SECRET="s", VERIFY_TOKEN="v", BOT_ID="b", OWNER_ID="u"),
            tmp.name + "/x.sqlite",
            answer,
            send,
        )
        self.c = TestClient(self.app)

    def post(self, mid, user="u", **msg):
        event = dict(
            sender=dict(id=user), recipient=dict(id="b"), message=dict(mid=mid, **msg)
        )
        raw = json.dumps(
            dict(object="instagram", entry=[dict(id="b", messaging=[event])])
        ).encode()
        r = self.c.post(
            "/webhook",
            content=raw,
            headers={
                "X-Hub-Signature-256": "sha256="
                + hmac.digest(b"s", raw, "sha256").hex()
            },
        )
        self.assertEqual(r.status_code, 200)
        self.app.state.drain()

    def test_chain(self):
        for i in ["A", "B", "A"]:
            self.post(
                i, attachments=[dict(type="ig_reel", payload=dict(title="clip" + i))]
            )
        self.assertEqual(self.sent, [])
        self.assertEqual(len(self.calls), 2)
        self.post("q", text="where", reply_to=dict(mid="A"))
        self.post("f", text="why", reply_to=dict(mid="out1"))
        self.assertEqual(len(self.sent), 2)
        self.assertIn("clipA", self.calls[-1][1])
        self.assertNotIn("clipB", self.calls[-1][1])
        self.assertIn("where", self.calls[-1][1])

    def test_security(self):
        self.assertEqual(self.c.post("/webhook", content="{}").status_code, 403)
        self.assertEqual(
            self.c.get(
                "/webhook?hub.mode=subscribe&hub.verify_token=v&hub.challenge=42"
            ).text,
            "42",
        )
        self.post("z", "other", text="bad")
        self.post("e", is_echo=True, text="echo")
        self.assertFalse(self.sent)

    def test_unknown(self):
        self.post("x", text="?", reply_to=dict(mid="missing"))
        self.assertFalse(self.calls)
        self.assertEqual(len(self.sent), 1)

    def test_chat(self):
        self.post("x", text="hello")
        self.post("y", text="again")
        self.assertIn("hello", self.calls[-1][1])

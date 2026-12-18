import asyncio
import hmac
import json
import sqlite3
import threading
import time
from contextlib import asynccontextmanager, closing
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse


def create(cfg, path, answer, send, extract=lambda url: ([], "")):
    owner = cfg.get("OWNER_ID")
    bot = cfg.get("BOT_ID")
    scope = json.dumps([bot, owner])
    wake = threading.Event()
    stop = threading.Event()

    def db():
        con = sqlite3.connect(path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    with closing(db()) as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS inbox(scope,mid,kind,question,parent,url,caption,root,context,outid,state default 'new',created INTEGER, UNIQUE(scope,mid))"
        )

    def process(con, row):
        mid, q, parent = row["mid"], row["question"], row["parent"]
        root, context, out = "chat", "", None
        if row["kind"]:
            root = "reel:" + mid
            frames, transcript = [], ""
            try:
                frames, transcript = extract(row["url"])
            except Exception as e:
                print("media:", type(e).__name__)
            context = (
                ("표본 화면 분석" if frames else "영상 접근 불가. 설명만 사용")
                + " / "
                + row["caption"]
            )
            if transcript:
                context += " 음성: " + transcript[:6000]
            if frames or row["caption"] or transcript:
                try:
                    context += "\n" + answer(
                        "장면 순서, 자막, 물체, 특징을 자세히 기록해.", context, frames
                    )
                except Exception as e:
                    print("analysis:", type(e).__name__)
                    context = "분석 실패. 설명만 사용: " + row["caption"]
            print(
                "share:",
                row["kind"],
                "frames:",
                len(frames),
                "audio:",
                bool(transcript),
            )
        else:
            prev = (
                con.execute(
                    "SELECT root,context FROM inbox WHERE scope=? AND state='done' AND (mid=? OR outid=?)",
                    (scope, parent, parent),
                ).fetchone()
                if parent
                else None
            )
            if prev:
                root = prev["root"]
            if parent and not prev:
                root = "missing:" + mid
                text = "원본을 확인하지 못했어요. 릴스를 다시 공유하고 그 메시지에 답장해 주세요."
            else:
                last = con.execute(
                    "SELECT context FROM inbox WHERE scope=? AND root=? AND state='done' ORDER BY rowid DESC LIMIT 1",
                    (scope, root),
                ).fetchone()
                context = last[0] if last else ""
                if prev and prev["context"] != context:
                    context += "\n직접 답장한 내용: " + prev["context"][-1000:]
                try:
                    text = answer(q, context, [])
                except Exception as e:
                    print("answer:", type(e).__name__)
                    text = "AI 연결에 실패했어요. 잠시 후 다시 질문해 주세요."
                if context.startswith(("영상 접근 불가", "분석 실패")):
                    text = (
                        "릴스 원본 영상은 Instagram 공식 API가 넘겨주지 않아 설명만 참고했어요. 영상까지 보려면 릴스를 저장하거나 화면 녹화한 파일을 이 DM으로 보내주세요.\n"
                        + text
                    )
            text = text[:900]
            context += "\n질문: " + q + "\n답: " + text
            if len(context) > 16000:
                context = context[:8000] + context[-8000:]
            with con:
                con.execute(
                    "UPDATE inbox SET state='sending' WHERE scope=? AND mid=?",
                    (scope, mid),
                )
            out = send(text)
            print("reply:", bool(parent), "matched:", bool(prev))
        with con:
            con.execute(
                "UPDATE inbox SET state='done',url='',caption='',root=?,context=?,outid=? WHERE scope=? AND mid=?",
                (root, context, out, scope, mid),
            )

    def drain():
        with closing(db()) as con:
            with con:
                con.execute(
                    "DELETE FROM inbox WHERE created < ?", (int(time.time()) - 2592000,)
                )
            while not stop.is_set():
                row = con.execute(
                    "SELECT * FROM inbox WHERE state='new' AND scope=? ORDER BY rowid LIMIT 1",
                    (scope,),
                ).fetchone()
                if not row:
                    break
                with con:
                    claimed = con.execute(
                        "UPDATE inbox SET state='working' WHERE scope=? AND mid=? AND state='new'",
                        (scope, row["mid"]),
                    ).rowcount
                if not claimed:
                    continue
                try:
                    if time.time() - row["created"] > 82800:
                        raise TimeoutError()
                    process(con, row)
                except Exception as e:
                    print(
                        "job failed:",
                        type(e).__name__,
                        getattr(getattr(e, "response", None), "status_code", None),
                    )
                    with con:
                        con.execute(
                            "UPDATE inbox SET state='failed',url='' WHERE scope=? AND mid=?",
                            (scope, row["mid"]),
                        )

    def worker():
        while not stop.is_set():
            wake.clear()
            drain()
            wake.wait(3600)

    @asynccontextmanager
    async def lifespan(app):
        t = threading.Thread(target=worker, daemon=True)
        t.start()
        yield
        stop.set()
        wake.set()
        await asyncio.to_thread(t.join, 5)

    app = FastAPI(lifespan=lifespan, openapi_url=None)
    app.state.drain = drain

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/webhook")
    def verify(request: Request):
        p = request.query_params
        if (
            not cfg.get("VERIFY_TOKEN")
            or p.get("hub.mode") != "subscribe"
            or not hmac.compare_digest(
                p.get("hub.verify_token", "").encode(), cfg["VERIFY_TOKEN"].encode()
            )
        ):
            raise HTTPException(403)
        return PlainTextResponse(p.get("hub.challenge", ""))

    @app.post("/webhook")
    async def receive(request: Request):
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 1048576:
                raise HTTPException(413)
        secret = cfg.get("APP_SECRET")
        if not secret or not hmac.compare_digest(
            request.headers.get("x-hub-signature-256", "").encode(),
            ("sha256=" + hmac.digest(secret.encode(), raw, "sha256").hex()).encode(),
        ):
            raise HTTPException(403)
        data = json.loads(raw)
        if data.get("object") != "instagram":
            return "ignored"
        with closing(db()) as con, con:
            for entry in data.get("entry", []):
                for event in entry.get("messaging", []):
                    m = event.get("message") or {}
                    who = event.get("sender", {}).get("id")
                    if (
                        not bot
                        or event.get("recipient", {}).get("id") != bot
                        or entry.get("id") != bot
                        or not m.get("mid")
                        or m.get("is_echo")
                        or m.get("is_deleted")
                        or who == bot
                    ):
                        continue
                    if not owner:
                        if cfg.get("PAIR_CODE") and m.get("text") == cfg["PAIR_CODE"]:
                            print("PAIR OWNER_ID:", who, flush=True)
                        continue
                    if who != owner:
                        continue
                    a = next(
                        (
                            a
                            for a in m.get("attachments", [])
                            if a.get("type")
                            in ("ig_reel", "reel", "video", "share", "ig_post", "image")
                        ),
                        {},
                    )
                    p = a.get("payload") or {}
                    if a:
                        print(
                            "attachment:",
                            a.get("type"),
                            sorted(p),
                            urlsplit(p.get("url") or "").netloc,
                            flush=True,
                        )
                    q = (m.get("text") or "").strip()
                    if not a and not q:
                        continue
                    parent = (m.get("reply_to") or {}).get("mid") or (
                        "?" if "reply_to" in m else None
                    )
                    con.execute(
                        "INSERT OR IGNORE INTO inbox(scope,mid,kind,question,parent,url,caption,created) VALUES(?,?,?,?,?,?,?,?)",
                        (
                            scope,
                            m["mid"],
                            a.get("type"),
                            q[:5000],
                            parent,
                            p.get("url") or "",
                            (p.get("title") or "")[:3000],
                            int(time.time()),
                        ),
                    )
        wake.set()
        return "ok"

    return app

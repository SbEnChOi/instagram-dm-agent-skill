# 웹훅 payload와 미디어

## 웹훅 기본 모양
```json
{
  "object": "instagram",
  "entry": [{
    "id": "<BOT_ID>",
    "time": 1797575313,
    "messaging": [{
      "sender":    {"id": "<보낸 사람 IGSID>"},
      "recipient": {"id": "<BOT_ID>"},
      "timestamp": 1797575313000,
      "message": {
        "mid": "aWdf...",
        "text": "질문 (답장일 때)",
        "reply_to": {"mid": "<답장 대상 메시지 mid>"},
        "attachments": [{"type": "...", "payload": {...}}]
      }
    }]
  }]
}
```
- 헤더 `X-Hub-Signature-256: sha256=<HMAC-SHA256(app_secret, raw_body)>`.
- `sender.id`는 앱별 범위 ID(IGSID). 사용자 이름이 아니다 → 페어링으로 알아낸다.
- 봇이 보낸 메시지도 `is_echo: true`로 돌아온다 → 무시.

## 공유 유형별로 실제로 오는 것 (2026-12 실측)
| 사용자 행동 | `type` | payload 키 | `url` 호스트 | 분석 가능 |
|---|---|---|---|---|
| 게시물 공유 | `ig_post` | `ig_post_media_id`, `title`, `url` | `lookaside.fbsbx.com` | 이미지 1장 + 캡션 |
| 릴스 공유 | `ig_reel` | `reel_video_id`, `title`, `url` | **`www.instagram.com`** (페이지 링크) | 캡션만 |
| 사진 직접 전송 | `image` | `url` | `lookaside.fbsbx.com` 등 CDN | 이미지 |
| 영상 직접 전송(저장본, 화면녹화) | `video` | `url` | CDN | 프레임 여러 장 + 음성 |
| 2026-02 이전 공유 | `share` | `url` | — | (폐지, `ig_post`로 대체) |

`title` = 원본 캡션. 문서에는 `ig_reel.url`이 영상이라고 되어 있지만 실제로는 페이지 링크가 온다(Meta 포럼 보고와 실측 일치).

### 릴스 영상을 얻으려는 시도와 결과
| 시도 | 결과 |
|---|---|
| `url` 그대로 다운로드 | 페이지 HTML — 그리고 스크래핑은 약관 위반 |
| `GET /{message-mid}?fields=attachments,shares` | 500 unknown error 또는 빈 첨부 |
| `GET /{bot}/conversations?fields=messages{attachments,shares}` | 공유 첨부 빈 값 |
| `GET /{reel_video_id}` | 권한 없음/미지원 |
| Business Discovery | 권한 #10 필요(고급 접근), 원작자 이름이 웹훅에 없음, 저작권 음악 릴스는 media_url 미제공 |
| oEmbed | 2025-11부터 썸네일 미제공 |

**결론**: 공유 릴스는 캡션만. 영상이 필요하면 사용자가 파일로 보낸다. 봇 답변에서 이 한계를 짧게 알린다(템플릿의 bot.py가 자동으로 앞에 붙임).

### 판단은 실측으로
payload 형식은 바뀐다. 다운로더를 고치기 전에 `bot.py`의 `attachment:` 로그(유형, 키, URL 호스트만)를 보고, 사용자에게 실제로 하나 공유해 달라고 해서 확인한다. 전체 서명 URL은 로그에 남기지 않는다.

## 답장(스와이프 답장) 연결
- 공유 메시지에 답장: `reply_to.mid` = 공유 메시지의 `mid` → 저장된 분석을 맥락으로 사용.
- 봇 답변에 답장: `reply_to.mid` = Send API가 돌려준 `message_id` → `outid` 열로 찾아 같은 `root`(콘텐츠) 맥락.
- 찾을 수 없음(30일 지나 삭제, 봇 시작 전 공유): "다시 공유하고 답장해 주세요" 안내. 최근 공유를 추측하지 않는다.
- 일반 DM(`reply_to` 없음): `root=chat` 맥락으로 이어지는 일반 대화.

## 처리 흐름 (bot.py)
1. 서명 검증 → 필터 → `inbox`에 `state=new`로 INSERT OR IGNORE → 200 즉시 응답 (Meta는 느린 응답을 재시도한다).
2. 워커: 공유면 `extract(url)` → 프레임/음성 → AI에게 "장면 순서, 자막, 물체, 특징을 자세히 기록" → `context` 저장, **답장 안 함**.
3. 질문이면 대상 맥락 + 질문 → AI 답변 → `state=sending` 후 Send API → `outid` 저장 → `done`.
4. 실패 시 `failed`. 전송 도중 죽은 메시지는 중복 발송 방지를 위해 다시 보내지 않는다.
5. 30일 지난 행 정리, 23시간 지난 미처리 작업은 건너뜀(24시간 메시징 창).

## 미디어 처리 (media.py)
- 허용 호스트: `*.fbcdn.net`, `*.cdninstagram.com`, `*.fbsbx.com`, HTTPS, 포트·userinfo 없음. 리다이렉트도 매번 재검사.
- 50MB 상한, 임시 폴더에 저장 후 처리 즉시 삭제.
- ffmpeg: 첫 프레임 + 3초 간격, 최대 20장, 640px. `-protocol_whitelist file`로 입력 파일 외 접근 차단.
- 음성: 최대 120초 mono 16kHz mp3 → `STT_MODEL`이 있으면 `/audio/transcriptions`.

## Send API
```
POST https://graph.instagram.com/v27.0/{BOT_ID}/messages      (Instagram Login)
POST https://graph.facebook.com/v27.0/{BOT_ID}/messages       (Unified)
Authorization: Bearer <ACCESS_TOKEN>
{"recipient": {"id": "<OWNER_ID>"}, "message": {"text": "..."}}
→ {"recipient_id": "...", "message_id": "..."}
```
텍스트 최대 1000자. 템플릿은 900자로 자른다.

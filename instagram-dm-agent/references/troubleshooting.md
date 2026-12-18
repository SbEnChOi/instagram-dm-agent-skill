# 증상별 문제 해결

먼저 로그를 본다: 로컬은 `live.py` 터미널, 서버는 `journalctl -u igagent -n 50 -o cat`, 터널은 `journalctl -u igagent-tunnel -n 30 -o cat`.

## 봇이 아무 반응이 없다 (로그에 아무것도 안 찍힘 = 웹훅 미도착)
순서대로 확인:
1. `curl https://<터널>/health` → 200? 아니면 서버/터널 다운.
2. 앱 웹훅 구독 — 콜백 URL이 **현재** 터널 주소인지, `active: true`, `messages` 포함. 앱 폴더에서(시크릿을 화면에 찍지 않음):
   ```bash
   .venv/bin/python -c "from dotenv import dotenv_values as d;import httpx;c=d('.env');print(httpx.get(f\"https://graph.facebook.com/v27.0/{c['APP_ID']}/subscriptions\",headers={'Authorization':f\"Bearer {c['APP_ID']}|{c['APP_SECRET']}\"}).json())"
   ```
   틀렸으면 `tunnel.py`를 재시작하거나 대시보드 웹훅에서 다시 등록.
3. 계정 구독: `live.py --subscribe` 다시 실행 → `True`.
4. 봇 계정 설정 → 메시지 → 연결된 도구 → **메시지 접근 허용** 켜짐.
5. 보내는 본계정이 앱 역할(Instagram 테스터 등)을 가졌는지 — 개발 모드는 역할 있는 계정 이벤트만 전달.
6. 대시보드 웹훅의 "테스트" 버튼으로 샘플 전송 → 로그 확인.

## 로그에 이벤트가 오는데 답이 없다
| 로그 | 원인 | 해결 |
|---|---|---|
| `Setup only. Missing: [...]` | `.env` 값 누락 | 목록의 키 채우고 재시작 |
| `Pairing only` | OWNER_ID 없음 | 페어링 단계 진행 |
| `PAIR OWNER_ID: ...` 만 찍힘 | 페어링 메시지 수신 정상 | 그 값을 OWNER_ID로 저장 후 재시작 |
| 아무 줄 없음, 다른 계정으로 보냄 | OWNER_ID 필터 | 본계정으로 보내기 |
| 공유 후 `share: ...`만 | **정상** (공유는 무응답) | 공유에 답장으로 질문 |
| `answer: HTTPStatusError` | AI 엔드포인트 오류(키, 모델명, 크레딧) | `live.py --ai-test` |
| `job failed: HTTPStatusError 400/401/190` | Meta 토큰 만료·권한 부족 | 토큰 재발급 → `connect.pyw` |
| `job failed: HTTPStatusError 400` + 24시간 | 메시징 창 지남 | 사용자가 새로 DM |
| `job failed: TimeoutError` | 23시간 넘은 작업 | 정상 건너뜀 |
| 403만 반복 (웹훅 POST) | APP_SECRET 불일치 | 앱 시크릿 다시 확인(재설정했으면 갱신) |

## "원본을 확인하지 못했어요" 답장
- 답장한 공유가 봇 시작 전이었거나 30일 넘어 삭제됨, 또는 다른 서버 DB.
- 해결: 다시 공유 → 그 메시지에 답장.

## "영상 대신 설명만 참고" / frames: 0
| 로그 `attachment:` 호스트 | 의미 |
|---|---|
| `www.instagram.com` (`ig_reel`) | Meta가 페이지 링크만 줌. **정상 한계** — 파일로 보내기 안내 |
| `lookaside.fbsbx.com` 인데 frames 0 | 다운로드/ffmpeg 문제 → `media type:`·`media bytes:` 로그 확인, 서버에서 `python -m unittest test_media` |
| 호스트 빈 값 | payload에 url 없음 → 캡션만 |

## 프레임은 있는데 답이 화면 내용을 모른다
비전 미지원 모델. `scripts/probe_vision.py` → `VISION_FAILED`면 모델 교체(예: gpt-4o 계열, Claude, Gemini 등 이미지 입력 지원 모델).

## 답장이 두 번 온다
템플릿은 같은 메시지(`mid`)를 DB에서 한 번만 선점해 처리하므로, 같은 DB를 쓰는 중복 프로세스로는 두 번 가지 않는다. 남는 원인:
1. **서로 다른 DB의 워커 두 개가 같은 이벤트를 받음** — 예: 봇 계정이 Meta 앱 두 개(옛 로컬용 앱 + 새 앱)에 구독돼 있음. `GET /{BOT_ID}/subscribed_apps`로 앱 목록 확인, 안 쓰는 앱은 대시보드에서 웹훅 해제/삭제.
2. 수정 전 옛 템플릿 코드 — 최신 `bot.py`로 교체.
프로세스 확인: Linux `pgrep -af 'live.py|tunnel.py'`, `systemctl status igagent`. Windows PowerShell `Get-CimInstance Win32_Process | ? CommandLine -match 'live.py|tunnel.py' | select ProcessId,CommandLine` (Git Bash의 `ps`는 python.exe 명령줄을 보여주지 않음).

## 웹훅 검증 실패 (대시보드 "콜백 URL을 확인할 수 없음")
- URL 끝에 `/webhook` 빠짐, 확인 토큰 불일치, 서버가 아직 안 뜸, 터널 주소 오타.
- 직접 확인: `curl "https://<터널>/webhook?hub.mode=subscribe&hub.verify_token=<VERIFY_TOKEN>&hub.challenge=ok"` → `ok`.

## `webhook update failed` 계속 반복 (tunnel.py)
- 1~2회는 DNS 전파로 정상. 계속되면: `APP_ID`가 숫자인지, `APP_SECRET` 맞는지, `VERSION=v27.0`인지, 서버에서 `graph.facebook.com` 접속 가능한지.

## 서버 시작 직후 크래시
- `unknown function: unixepoch` → 오래된 SQLite. 템플릿 원본 사용.
- `PermissionError` → `/var/lib/igagent` 소유자·권한, `.env` 600 소유자 igagent.
- `cloudflared missing` → `/usr/local/bin/cloudflared` 설치 또는 `CLOUDFLARED` 환경변수.

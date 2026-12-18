# instagram-dm-agent — AI 에이전트용 스킬

Instagram 계정 하나를 **AI DM 봇**으로 만드는 과정을 AI 코딩 에이전트(Claude Code, Codex, Hermes 등)가 처음부터 끝까지 안내·구축하도록 만든 스킬입니다.

- 릴스·게시물을 봇에게 **공유** → 봇은 조용히 분석해 저장
- 공유 메시지에 **밀어서 답장**으로 질문 → 그 콘텐츠 기준으로 AI가 DM 답변
- 일반 DM → AI 채팅
- Meta **공식 API만** 사용 (비공식 로그인·스크래핑 없음)

> ⚠️ 2026년 기준 Meta는 공유된 **릴스의 영상 파일을 주지 않습니다**(캡션만). 게시물 이미지, DM으로 직접 보낸 사진·영상은 화면까지 분석됩니다. 자세한 내용은 `instagram-dm-agent/references/webhook-and-media.md`.

## 설치

스킬 폴더 `instagram-dm-agent/`를 에이전트의 스킬 디렉터리에 복사합니다.

| 에이전트 | 위치 |
|---|---|
| Claude Code | `~/.claude/skills/instagram-dm-agent/` |
| Codex / Gemini CLI / 공용 | `~/.agents/skills/instagram-dm-agent/` |
| Hermes Agent | `~/.hermes/skills/instagram-dm-agent/` (Windows: `%LOCALAPPDATA%\hermes\skills\...`) |

```bash
git clone https://github.com/SbEnChOi/instagram-dm-agent-skill
cp -r instagram-dm-agent-skill/instagram-dm-agent ~/.claude/skills/
```

그다음 에이전트에게 이렇게 말하면 됩니다:

> 내 인스타 계정 `@my_bot`을 AI 봇으로 만들어줘. 릴스를 보내고 답장으로 질문하면 분석해서 답하게.

## 구성

```
instagram-dm-agent/
├── SKILL.md                     # 전체 절차, 체크포인트, 불변식, 흔한 실수
├── references/
│   ├── meta-setup.md            # Meta 개발자 앱 단계별 설정
│   ├── webhook-and-media.md     # payload 실측, 공유 유형별 한계, 답장 연결
│   ├── deploy.md                # 로컬 / Linux systemd / 터널 선택지
│   ├── policy.md                # 계정 정지 위험과 1차 출처
│   └── troubleshooting.md       # 증상별 해결
├── scripts/probe_vision.py      # AI 모델이 실제로 이미지를 보는지 확인
└── templates/app/               # 바로 쓰는 Python(FastAPI) 봇 + 테스트 12개
```

## 요구 사항
- Instagram **프로페셔널** 계정(봇), 명령을 보낼 본계정
- Meta 개발자 계정 (앱은 개발 모드로 충분 — 본인 계정만 쓰면 심사 불필요)
- Python 3.11+, 비전 지원 OpenAI 호환 AI 엔드포인트
- 상시 운영 시 Linux 서버 (외부 포트 개방 불필요, Cloudflare Tunnel 사용)

## 테스트
```bash
cd instagram-dm-agent/templates/app
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest     # Ran 12 tests ... OK
```

## 라이선스
MIT. Instagram/Meta 정책 준수 책임은 사용자에게 있습니다. `references/policy.md`를 먼저 읽어 주세요.

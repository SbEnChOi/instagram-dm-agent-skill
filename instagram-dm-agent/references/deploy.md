# 실행과 배포

## A. 로컬 PC (테스트용, PC가 켜져 있을 때만 동작)
```bash
cd ~/ig-agent
.venv/bin/python live.py                                   # 터미널 1
cloudflared tunnel --url http://127.0.0.1:8766            # 터미널 2 (https://*.trycloudflare.com 출력)
```
- Meta 대시보드 웹훅: 콜백 `https://<출력된 주소>/webhook`, 확인 토큰 `VERIFY_TOKEN`, `messages` 구독.
- 또는 `.env`에 `APP_ID`가 있으면 터미널 2 대신 `CLOUDFLARED=$(which cloudflared) .venv/bin/python tunnel.py` (자동 등록).
- `live.py --subscribe` → `True`.
- Windows Git Bash: 경로는 `.venv/Scripts/python`.
- cloudflared 설치: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ (Windows `winget install Cloudflare.cloudflared`, macOS `brew install cloudflared`).

## B. Linux 서버 (상시 운영, 권장)
요구: systemd, Python 3.11+, 외부로 나가는 HTTPS. 들어오는 포트 개방 불필요(터널 사용).

```bash
# 1) 사용자·디렉터리
sudo useradd --system --home /var/lib/igagent --shell /usr/sbin/nologin igagent
sudo mkdir -p /opt/igagent /var/lib/igagent
# 2) 코드 (읽기 전용) — 로컬에서 rsync/scp
sudo cp bot.py live.py media.py tunnel.py requirements.txt /opt/igagent/
sudo python3 -m venv /opt/igagent/.venv
sudo /opt/igagent/.venv/bin/pip install -r /opt/igagent/requirements.txt
sudo chown -R root:igagent /opt/igagent && sudo chmod -R o-rwx /opt/igagent
# 3) 상태 (.env 600)
sudo install -o igagent -g igagent -m 600 .env /var/lib/igagent/.env
sudo chown igagent:igagent /var/lib/igagent && sudo chmod 700 /var/lib/igagent
# 4) cloudflared (공식 릴리스, 체크섬 확인 권장)
curl -fsSLo /tmp/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
sudo install -m 755 /tmp/cloudflared /usr/local/bin/cloudflared
# 5) 서버에서 테스트 먼저 (테스트 파일도 복사해서 임시 폴더에서)
# 6) 서비스
sudo cp deploy/igagent.service deploy/igagent-tunnel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now igagent.service igagent-tunnel.service
```
`.env`에 `APP_ID`, `APP_SECRET`, `VERIFY_TOKEN`, `BOT_ID`, `ACCESS_TOKEN`, `LOGIN`, `VERSION`, `OWNER_ID`, `BASE_URL`, `API_KEY`, `MODEL`이 모두 있어야 정상 모드.

확인:
```bash
systemctl is-active igagent igagent-tunnel                     # active active
curl -s 127.0.0.1:8766/health                                  # {"ok":true}
journalctl -u igagent-tunnel -n 20 -o cat | grep 'webhook ready'
journalctl -u igagent -f -o cat                                # 실시간 로그
```
첫 등록은 DNS 전파 때문에 `webhook update failed: HTTPStatusError`가 한 번 나고 10초 뒤 재시도해 `webhook ready`가 되는 것이 정상.

### 서버 함정
- **SQLite 버전**: 템플릿은 `unixepoch()`를 쓰지 않는다. 코드를 고칠 때도 Python에서 시간을 넘긴다(RHEL/Rocky 8은 3.26).
- **기존 리버스 프록시(Caddy/Nginx)가 80/443 사용 중**: 건드리지 말고 터널을 쓴다. 기존 프록시에 붙이고 싶으면 `/webhook` 경로만 `127.0.0.1:8766`으로 프록시.
- **워커는 하나만**: 서버로 옮긴 뒤 로컬 `live.py`와 터널을 끈다.
- **이전 시 DB**: `sqlite3 data.sqlite ".backup new.sqlite"`로 복사(실행 중 파일 복사 금지).
- 서비스 유닛은 `ProtectSystem=strict`, 쓰기는 `/var/lib/igagent`만.

### 코드 업데이트
```bash
sudo cp bot.py /opt/igagent/ && sudo chown root:igagent /opt/igagent/bot.py
sudo systemctl restart igagent        # 터널은 그대로 두면 URL 유지
```

## C. 터널 선택지
| 방식 | 장점 | 단점 |
|---|---|---|
| Cloudflare Quick Tunnel (템플릿 기본) | 계정 불필요, 즉시 | 재시작마다 URL 바뀜 → `tunnel.py`가 자동 재등록 |
| Cloudflare Named Tunnel | 고정 도메인 | Cloudflare 계정+도메인 필요. `tunnel.py` 대신 `cloudflared tunnel run`, 웹훅은 한 번만 등록 |
| Tailscale Funnel | 고정 `*.ts.net` 주소, 포트포워딩 불필요 | 베타, MagicDNS·HTTPS·funnel 속성 필요, 443/8443/10000만. **Tailscale Serve는 tailnet 내부 전용이라 Meta가 못 들어옴** |
| 공인 IP + 리버스 프록시 | 일반적 | 도메인·인증서 관리 필요 |

## D. 서버 없이 PC만 쓸 때 시간대 운영
PC 작업 스케줄러/cron으로 `live.py`와 터널을 정해진 시간에 켜고 끈다. 꺼진 동안 온 메시지는 Meta가 잠시 재시도하다 버리므로 놓칠 수 있다. 상시 운영이 목적이면 B를 쓴다.

## E. GUI 없는 서버에서 자격증명 넣기
`connect.pyw` 대신 로컬에서 저장한 `.env`를 `scp`로 올리거나, 서버에서 다음을 실행(입력이 화면·히스토리에 남지 않음):
```bash
cd /var/lib/igagent && sudo -u igagent /opt/igagent/.venv/bin/python - <<'PY'
import getpass, httpx
from pathlib import Path
import sys; sys.path.insert(0, "/opt/igagent")
from live import configure
with httpx.Client(timeout=15) as c:
    configure(c, Path(".env"), getpass.getpass("App secret: "), getpass.getpass("Access token: "))
print("saved")
PY
```

# 실행과 배포

## A. 로컬 PC (테스트용, PC가 켜져 있을 때만 동작)
```bash
cd ~/ig-agent
.venv/bin/python live.py                                   # 터미널 1
cloudflared tunnel --url http://127.0.0.1:8766            # 터미널 2 (https://*.trycloudflare.com 출력)
```
- Meta 대시보드 웹훅: 콜백 `https://<출력된 주소>/webhook`, 확인 토큰 `VERIFY_TOKEN`, `messages` 구독.
- 또는 `.env`에 `APP_ID`가 있으면 터미널 2 대신 `.venv/bin/python tunnel.py` (PATH의 cloudflared를 자동으로 찾고, 새 주소를 Meta에 자동 등록). 못 찾으면 `CLOUDFLARED=<cloudflared 실행파일 전체 경로>` 지정. Windows Git Bash에서는 `CLOUDFLARED="$(cygpath -w "$(which cloudflared)")"`.
- `live.py --subscribe` → `True`.
- Windows Git Bash: 경로는 `.venv/Scripts/python`. PowerShell에서는 `curl` 대신 `curl.exe`를 쓴다(`curl`은 Invoke-WebRequest 별칭).
- cloudflared 설치: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ (Windows `winget install Cloudflare.cloudflared`, macOS `brew install cloudflared`).

## B. Linux 서버 (상시 운영, 권장)
요구: systemd, **Python 3.11+** (RHEL/Rocky 8·9의 `python3`는 3.6/3.9 → `sudo dnf install python3.11`; Ubuntu 22.04는 `sudo apt install python3.11-venv`), 외부로 나가는 HTTPS. 들어오는 포트 개방 불필요(터널 사용).
아래 명령은 **로컬 `~/ig-agent`(단계 2~6을 마친 폴더)를 서버의 `~/ig-agent`로 복사한 뒤**, 그 폴더에서 실행한다: `scp -r ~/ig-agent server:~/` (`.venv`는 빼도 됨).

```bash
cd ~/ig-agent
PY=python3.11
# 1) 사용자·디렉터리
sudo useradd --system --home /var/lib/igagent --shell /usr/sbin/nologin igagent
sudo mkdir -p /opt/igagent /var/lib/igagent
# 2) 코드 (읽기 전용)
sudo cp bot.py live.py media.py tunnel.py requirements.txt /opt/igagent/
sudo $PY -m venv /opt/igagent/.venv
sudo /opt/igagent/.venv/bin/pip install -r /opt/igagent/requirements.txt
sudo chown -R root:igagent /opt/igagent && sudo chmod -R o-rwx /opt/igagent
# 3) 상태 (.env 600) — 이 폴더의 .env
sudo install -o igagent -g igagent -m 600 .env /var/lib/igagent/.env
sudo chown igagent:igagent /var/lib/igagent && sudo chmod 700 /var/lib/igagent
# 4) cloudflared (공식 릴리스. ARM 서버는 -arm64)
curl -fsSLo /tmp/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
sudo install -m 755 /tmp/cloudflared /usr/local/bin/cloudflared
# 5) 서버에서 테스트 먼저 (서버의 SQLite/ffmpeg로 확인)
T=$(mktemp -d) && cp bot.py live.py media.py tunnel.py test_*.py $T/ && (cd $T && /opt/igagent/.venv/bin/python -m unittest) ; rm -rf $T
#    → "Ran 12 tests ... OK" 가 아니면 멈추고 troubleshooting.md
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
- **워커는 하나만**: 서버로 옮긴 뒤 로컬 `live.py`와 터널을 끈다. 로컬에서 `tunnel.py`를 다시 켜면 Meta 콜백이 로컬 주소로 덮어써져 서버가 이벤트를 못 받는다.
- **이전 시 DB**(선택, 기존 대화 맥락 유지): 로컬에서 `sqlite3 data.sqlite ".backup data.migrate.sqlite"`(sqlite3 CLI 필요, 없으면 `python -c "import sqlite3;s=sqlite3.connect('data.sqlite');d=sqlite3.connect('data.migrate.sqlite');s.backup(d)"`) → 서버로 복사 → `sudo systemctl stop igagent && sudo install -o igagent -g igagent -m 600 data.migrate.sqlite /var/lib/igagent/data.sqlite && sudo systemctl start igagent`. 실행 중인 DB 파일을 그냥 복사하지 않는다.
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
PC가 켜진 동안만 동작한다. 꺼진 동안 온 메시지는 Meta가 몇 시간 재시도하다 버리므로 놓칠 수 있다. 상시 운영이 목적이면 B를 쓴다.
- Linux/macOS cron 예 (08:00 시작, 01:00 종료):
  ```
  0 8 * * *  cd ~/ig-agent && nohup .venv/bin/python live.py >> live.log 2>&1 &
  1 8 * * *  cd ~/ig-agent && nohup .venv/bin/python tunnel.py >> tunnel.log 2>&1 &
  0 1 * * *  pkill -f 'ig-agent.*(live|tunnel).py' ; pkill -f 'cloudflared tunnel'
  ```
- Windows: 작업 스케줄러에서 "매일 08:00" 트리거로 `C:\Users\<me>\ig-agent\.venv\Scripts\pythonw.exe live.py`(시작 위치 `C:\Users\<me>\ig-agent`)와 `tunnel.py` 두 작업, "매일 01:00"에 `taskkill /F /IM cloudflared.exe` 와 해당 python 작업 종료(작업 속성 → 설정 → "다음 시간 이상 실행되면 중지: 17시간"이 간단).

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

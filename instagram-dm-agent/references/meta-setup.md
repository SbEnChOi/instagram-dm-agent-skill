# Meta 개발자 앱 설정 (단계별)

화면 문구는 한국어 UI 기준, 괄호 안은 영어 UI. Meta는 메뉴를 자주 바꾸므로 **문구가 다르면 같은 의미의 항목**을 찾는다. 항상 사용자가 로그인한 실제 대시보드를 보고 판단한다.

## 로그인 방식 선택

| | Instagram Login (권장, 새로 시작할 때) | Facebook Login / Unified |
|---|---|---|
| API 호스트 | `graph.instagram.com` | `graph.facebook.com` |
| 토큰 접두사 | 보통 `IG...` | 보통 `EAA...` |
| Facebook 페이지 | 불필요 | 경우에 따라 필요 |
| 비즈니스 포트폴리오 | 불필요 | 토큰 생성에 필요할 수 있음 |
| 계정 조회 | `GET /me?fields=user_id,username` | `GET /me/assigned_instagram_accounts?fields=id,username` |
| 권한 | `instagram_business_basic`, `instagram_business_manage_messages` | `instagram_basic`, `instagram_manage_messages` |

템플릿(`live.py`)은 토큰 접두사로 `LOGIN=instagram|unified`를 정해 호스트를 고른다. **패널 제목이 아니라 실제 토큰·호스트·권한이 일치하는지** 확인한다.

## 1. 개발자 등록
- https://developers.facebook.com → 시작하기. 루프가 돌면 https://developers.facebook.com/apps/creation/ 로 직접 이동.
- 등록 대화상자가 뜨면 등록이 안 끝난 것(전화/이메일 인증). **사용자가 직접** 진행.
- "내 앱"에 같은 용도의 앱이 이미 있는지 먼저 확인(중복 생성 방지).

## 2. 앱 만들기
1. 앱 만들기 → 앱 이름(예: `MyDMAgent`), 연락처 이메일.
2. 이용 사례: 필터 **비즈니스 메시지(Business messaging)** → **Instagram에서 메시지 및 콘텐츠 관리 (Manage messages and content on Instagram)**. "추천"에 안 보일 수 있다.
3. 비즈니스 포트폴리오: Instagram Login이면 건너뛰어도 됨.
4. 앱은 **개발 모드(게시 안 함)** 로 둔다. 본인 사용에는 게시가 필요 없다.

## 3. Instagram 테스터 추가 (봇 계정 + 본계정 모두)
1. 앱 대시보드 → **앱 역할 → 역할** → 사람 추가 → "이 앱에 대한 추가 역할" → **Instagram 테스터** (일반 "테스터" 아님).
2. 봇 계정 사용자 이름을 정확히 검색해 추가.
3. 봇 계정으로 https://www.instagram.com/accounts/manage_access/ → **테스터 초대** 탭 → 수락. (모바일 앱: 설정 → 웹사이트 권한/앱 및 웹사이트 → 테스터 초대)
4. 역할 페이지를 새로고침해 "대기 중"이 사라졌는지 확인.

## 4. API 설정 & 토큰 생성
이용 사례 → **맞춤 설정(Customize)** → "Instagram 로그인을 통한 API 설정" (또는 비슷한 이름).
1. **필수 메시징 권한 추가** — `instagram_business_basic`, `instagram_business_manage_messages`.
2. **액세스 토큰 생성** → 봇 계정 추가 → Instagram 로그인/허용(사용자 직접) → 토큰 표시.
   - 토큰은 한 번만 보인다. **먼저 `connect.pyw`를 띄워 두고**, 사용자가 복사해 바로 붙여넣게 한다.
3. **웹훅 구성** — 콜백 URL `https://<터널>/webhook`, 확인 토큰 = `.env`의 `VERIFY_TOKEN`, 확인 및 저장 → `messages` 필드 구독 켜기. (서버 배포에서 `tunnel.py`를 쓰면 자동)
4. 앱 시크릿: **앱 설정 → 기본 설정 → 앱 시크릿 코드 → 보기**(비밀번호 재입력, 사용자 직접). 앱 ID도 같은 화면.

### Unified/Facebook Login에서 "먼저 1단계에서 구성을 선택하세요"
- 1단계 구성 드롭다운에서 **Instagram Login 호환 구성**을 만들거나 선택 → 권한 편집에서 메시징 권한 유지 → "이 구성 사용".
- 그래도 계정 선택 목록이 비면: Business Suite → 설정 → 계정 → **Instagram 계정**에서 봇 계정을 포트폴리오에 추가(연결된 광고 계정이 따라 이동할 수 있다는 경고 확인, 사용자 승인 후). 그 뒤 토큰 생성을 **처음부터 다시** 연다(열려 있던 선택 창은 예전 목록을 유지).
- 광고 계정 생성 드롭다운은 건너뛴다.

## 5. 두 가지 구독 모두 확인
| 범위 | 확인 | 설정 |
|---|---|---|
| 앱 웹훅 | `GET /{app-id}/subscriptions` (Bearer `{app-id}|{app-secret}`) → `object=instagram`, `active=true`, 콜백 URL, `messages` | 대시보드 웹훅 또는 `POST /{app-id}/subscriptions` (`tunnel.register`) |
| 계정 구독 | `GET /{ig-user-id}/subscribed_apps` | `live.py --subscribe` (`POST /{ig-user-id}/subscribed_apps subscribed_fields=messages`) |

하나만 있으면 이벤트가 오지 않는다.

## 6. 토큰 수명
- Instagram Login 사용자 토큰: 장기 토큰 60일. 만료 전 `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=...` 로 갱신(토큰이 24시간 이상 지났을 때 가능). 대시보드에서 다시 생성해도 된다.
- 만료 증상: Send API가 401/190 오류 → 로그 `job failed: HTTPStatusError 401`.
- 새 토큰은 `connect.pyw`로 다시 저장(같은 계정이 아니면 거부됨).

## 7. 개발 모드 제한
- 앱 역할이 있는 계정(관리자, 개발자, Instagram 테스터)과의 대화만 웹훅이 온다.
- 따라서 본계정도 앱 역할(Instagram 테스터)이 필요할 수 있다. 본계정 DM에 이벤트가 안 오면 본계정을 테스터로 추가한다.

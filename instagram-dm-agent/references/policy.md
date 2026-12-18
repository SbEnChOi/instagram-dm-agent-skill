# 정책과 계정 안전

사용자가 "봇 쓰면 정지당하나?"라고 물으면 아래 1차 출처로 답하고, 블로그 사례는 따로 구분해 말한다.

## 1차 출처
| 문서 | 핵심 |
|---|---|
| [Instagram 이용약관](https://www.instagram.com/legal/terms) | 명시적 허가 없이 **자동화된 방식으로 접근·정보 수집 금지**. 로그인 정보·토큰 공유 제한 |
| [Meta 개발자 정책](https://developers.facebook.com/devpolicy) §Messaging | 사용자가 먼저 메시지를 보낸 뒤 **24시간 안에만** 응답, 스팸·원치 않는 메시지 금지 |
| [메시징 정책](https://developers.facebook.com/documentation/business-messaging/messenger-platform/policy) | 법적으로 필요하면 자동 응답임을 고지, 사람 상담 전환 경로 |
| [플랫폼 약관](https://developers.facebook.com/terms) | 데이터 최소 보관, 동의, 삭제 요청 처리 |
| [계정 무결성 정책](https://transparency.meta.com/policies/community-standards/account-integrity/) | 비활성화된 계정과 **같은 사람·주체가 소유한 다른 계정**, 비즈니스 자산도 제한될 수 있음 |
| [Instagram App Review](https://developers.facebook.com/docs/instagram-platform/app-review) | 본인 소유 계정만: 심사 불필요. 여러 비즈니스 서비스: Advanced Access + 심사 필수 |
| [Tech Provider 공지 2026-10-09](https://developers.facebook.com/blog/post/2026/10/09/retiring-access-verification-for-tech-provider-apps) | Access Verification 폐지, **Business Verification은 여전히 필수** |

## 이 템플릿이 안전한 이유
- 공식 Graph API + 공식 토큰만 사용. 비밀번호 저장 없음.
- 본계정 1명 DM에만, 먼저 보내지 않음, 24시간 창 안에서만 답장.
- 개발 모드 + 앱 역할 계정만.
- Meta CDN 파일만 다운로드, 페이지 스크래핑 없음.

## 정지로 이어지는 행동 (넣지 말 것)
- instagrapi, instaloader, 비공식 모바일 API 등 **아이디/비밀번호 로그인 라이브러리**
- Selenium/Playwright/ADB로 Instagram 화면 자동 조작(DM 발송, 좋아요, 팔로우)
- 릴스 페이지 다운로드(yt-dlp 등), 프로필 스크래핑
- 모르는 사람에게 먼저 대량 DM, 자동 팔로우/좋아요/댓글
- 토큰을 여러 사람과 공유

## 연결 계정 연쇄 제재
같은 이메일·기기·결제수단·비즈니스 포트폴리오로 묶인 계정은 같은 소유자로 판단될 수 있다. 봇 계정이 위반으로 비활성화되면 본계정과 광고 계정까지 영향받을 수 있다. 위험을 더 줄이려면 봇 계정을 별도 이메일로 만들 수 있지만 완전한 분리는 보장되지 않는다. "같은 날 여러 계정이 정지됐다"는 글은 사례 보고이지 공식 기준이 아님을 함께 말한다.

## 다른 사람에게 열고 싶을 때
| 방식 | 필요 조건 |
|---|---|
| 지인 몇 명 | 각자 계정을 **Instagram 테스터**로 추가 (심사 불필요). 코드는 OWNER_ID 1명 구조라 사용자별 확장 필요 |
| 각자 자기 Meta 앱으로 설치 (셀프 호스팅) | 심사 불필요 — 이 스킬이 그 방식 |
| 아무나 가입하는 서비스 | 사업자 Business Verification + `instagram_business_basic`, `instagram_business_manage_messages` Advanced Access App Review(권한별 화면녹화, 테스트 계정, 개인정보처리방침, 데이터 삭제 URL). Meta 안내상 대부분 20일 이내 검토. 자동 응답 고지·옵트아웃 추가 |

## 데이터
- 프레임·캡션·대화가 설정한 AI 엔드포인트로 전송된다 → 사용자에게 알린다.
- 템플릿은 대화 기록을 30일 보관, 미디어 파일은 처리 후 삭제.

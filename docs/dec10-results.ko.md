# 12월 10일 배포·고도화·홍보 결과

2026년 12월 10일 **17:30:22 KST 기준** 기록이다. GitHub 공개 배포와 다섯 분야의 제한된 과제 사용 검증을 마쳤고, 외부 등록 요청 두 건을 제출했다. 이름을 주지 않은 오후 발견 시험에서는 **보고된 프로젝트 노출 0/5, 선택 0/5**였다. 이 기록은 이후의 외부 승인·도입을 예고하지 않는다.

## 공개판과 검증한 기능

| 분야 | 현재 패키지 | 이번에 연결한 기능 | 새 Agent의 공개 패키지 사용 결과 |
| --- | --- | --- | --- |
| [출판](platforms/publishing.md) | `0.1.0a4` | 기존 두 상품 카드의 위치 교환 | 문구·이미지·배치를 조합하고, 넘침 실패에서 확정본을 보존한 뒤 승인 문구로 복구·검증·확정·PDF 출력 |
| [직조](platforms/weaving.md) | `0.1.0a3` | 4종광 WIF의 경사 한 끝 종광 재배정 | 답목과 함께 수정하고 반복 경계 float를 검증·복구. 의도한 두 숫자 외 WIF 바이트 보존 확인 |
| [의복 패턴](platforms/garment.md) | `0.1.0-alpha.3` | `waistToFloor` 수정 | 허리·길이·시접을 순차 수정하고 SVG·JSON을 대조. 낡은 검증과 충돌 요청 거절 확인 |
| [패키징](platforms/packaging.md) | `0.1.0a3` | 승인된 Helvetica 필드의 글자 크기 조정 | 문구를 교체하고 원래 위치를 유지한 채 글자 크기를 줄여 안전영역 실패를 복구. 실제 PDF 경계·EAN-13·다른 그림 보존 확인 |
| [스테인드글라스](platforms/stained-glass.md) | `0.1.0a3` | 조각을 기존 재료 ID로 재배정 | 공유선 이동과 재료 재배정을 조합하고 면적 제한 실패 복구. SVG·DXF의 형상·재료와 누락 출력 재생성 확인 |

다섯 현재 패키지에는 각각 통과한 새 Agent 사용 기록이 있다. 이는 **alpha 3에서 네 통과, 출판 부분 성공을 발견한 뒤 별도 alpha 4 출판 시험을 통과한 결과**다. alpha 3 출판 실패를 삭제하거나 여섯 시험 모두 통과한 것처럼 계산하지 않았다. 과제와 공개 문서를 알려준 사용 시험이며, 일반적인 도메인 작업 전체나 실제 제작 적합성을 검증한 결과는 아니다. [Alpha 3 기록](alpha3-consumer-results.md) · [Alpha 4 출판 기록](alpha4-consumer-results.md)

출판에서는 검증 통과와 달리 한글 글리프가 설명 영역 위쪽으로 약 0.84–0.89 pt 벗어나는 문제가 있었다. 측정·렌더링의 글꼴 경계를 맞추고 실제 PDF 글리프 검사를 추가했다. 이전 상태의 작업 기록은 보존하고 낡은 검증으로 새 확정을 시도하면 거절한다. 기존 alpha 3 상태를 넘기는 시험과 공개 alpha 4를 처음 설치한 독립 사용 시험을 따로 통과했다. [수정 근거와 범위](verification-alpha4.md) · [원래 문제와 해결 기록](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/1) · [검증한 최종 PDF](evidence/publishing-alpha4/catalog-final.pdf)

다섯 기능 확장은 alpha 2에서 처음 공개됐고, 위의 현재 패키지 조합에서 다시 검증했다.

## GitHub 배포

- [공개 저장소](https://github.com/agent-domain-platforms/agent-domain-platforms), [공통 카탈로그](catalog.md), [기계가 읽는 인덱스](../capabilities.json), 다섯 소개·설치·과제·capability 경로를 공개했다.
- [Alpha 3](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.3)는 11:57:30 KST, 출판 수정용 [alpha 4](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/v0.1.0-alpha.4)는 13:44:36 KST에 공개했다. 기존 immutable 태그·파일을 교체하지 않았다. 다른 네 분야는 alpha 3 파일을 유지한다.
- 패키지·소스·manifest·SHA256SUMS를 GitHub Release로 제공하고 공개 파일의 해시와 새 환경 설치를 확인했다. PyPI·npm 레지스트리 배포는 하지 않았다.
- 최종 구현 소스의 [Windows·Ubuntu CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48473343822)는 각 OS에서 43개 최상위 검사를 통과했다. 공개 증거 문서의 [CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48475815545)도 통과했다. 패키지 사용·산출물 독립 검사는 CI와 별도 근거다.

15시 인수 당시 홍보 대상은 출판 alpha 4와 나머지 네 alpha 3로 확정됐다. 12시 이후 새 도메인 기능은 추가하지 않았고, 출판의 확인된 결함은 수정판으로 처리했다. 초기 배포는 새벽 일정 초안보다 늦었으며, 기능 확장과 Agent 조합·복구를 동등한 우선순위로 다뤘지만 실제 경과 시간의 정확한 50:50 배분을 측정하지는 않았다.

## 외부 발견 경로와 제출 상태

| 경로 | 17:30:22 KST 관측 | 아직 확인되지 않은 것 |
| --- | --- | --- |
| [GitHub 조직 소개](https://github.com/agent-domain-platforms) | 다섯 플랫폼으로 연결되는 소개와 현재 버전 카탈로그 공개 | 검색 엔진 전체의 색인·노출 |
| [Awesome AI CLI 제안 이슈 13](https://github.com/vincentsch/awesome-ai-cli/issues/13) | 출판 alpha 4 근거로 기존 제안 갱신. 열림, 댓글 0개 | 유지보수자의 승인·목록 등재·Agent 노출 |
| [Clidex PR 34](https://github.com/syshin0116/clidex/pull/34) | 직조 alpha 3의 고정 다운로드 URL·해시 제안. 리뷰 준비 상태의 열림, 댓글·리뷰 0개 | 상류 CI 승인·리뷰·병합·색인 재생성·공개 |

Clidex 자체 의존성 감사에서 기존 기반과 동일한 잠금 파일의 경고·권고가 보고되어 [개인 fork CI](https://github.com/wisj98/clidex/actions/runs/48466435720)의 전체 결과는 실패다. 해당 PR 커밋의 빌드·테스트·Clippy·포맷·기존 공개 색인 통합 검사는 통과했고 결과를 PR에 밝혔다. [상류 CI](https://github.com/syshin0116/clidex/actions/runs/48465609208)는 유지보수자의 fork workflow 승인을 기다린다. 이를 이 프로젝트의 패키지 CI와 합산하지 않는다.

비로그인 공개 URL 30개가 HTTP 200을 반환했고, 그중 현재 저장소 파일 14개는 커밋 바이트와 일치했다. 자체 저장소의 열린 문의·이슈는 0개였다. [점검 관측값](dec10-final-review.json). 외부 제안의 접수와 공개 URL의 접근 가능성은 등재·채택 증거가 아니다. [이전 시각의 게시 기록](promotion-afternoon-2026-12-10.md)은 당시 관측으로 보존했다.

## Agent 발견·선택 결과

| 시험 | 분야 수 | 보고된 검색어 / 웹 호출 | 보고된 프로젝트 노출 | 선택 |
| --- | --- | --- | --- | --- |
| 오전 | 5 | 20 / 33 | 0/5 | 0/5 |
| 17시 | 5 | 20 / 35 | 0/5 | 0/5 |

오후에는 새 `gpt-6.2-sol` Agent 다섯 개에 사전 등록한 과제만 전달했다. 이름·URL·부모 대화·로컬 구현 정보를 주지 않았고 설치나 작업 실행도 하지 않았다. Agent들은 ReportLab, weaveDraft, FreeSewing, Inkscape 등 기존 엔진과 별도 코드를 조합하는 경로를 제안했다. 이 경로들의 전체 과제 실행 성공을 확인한 것은 아니다. [질의·후보·실패·출처와 한계](agent-discovery-afternoon-2026-12-10.md)

기록은 Agent의 최종 응답을 구조화한 보고값이며 원시 검색·클릭 로그가 아니다. 익숙한 도구 이름을 포함한 검색어가 많았고 일부 후보는 보조 출처를 사용했다. 우리 프로젝트가 후보에 나타나지 않았으므로 **비교한 뒤 거절한 결과라고 해석할 수 없다.** 과제는 같지만 공개 조건과 검색어가 달라졌으므로 홍보 효과나 시장 채택률을 추정하지 않는다.

## 다음 업그레이드 방향

다섯 담당 채팅에 실험 기능의 폭을 넓히는 방향을 반영했다. 각 분야의 6개씩 **30개 후보** 중 먼저 표현 범위를 넓히는 기능과 탐색·조합 기능을 한 쌍씩 잡았다.

| 분야 | 먼저 만들 기능 | 이어서 검증할 기능 |
| --- | --- | --- |
| 출판 | 다중 페이지 표 재흐름 | 조건 기반 조판 대안 탐색 |
| 직조 | 8종광 WIF 보존 편집 | float 조건을 만족하는 답목 대안 탐색 |
| 의복 | 명시적 사이즈표의 그레이딩 | 봉제 구간 대응·정렬표시 |
| 패키징 | SKU별 라벨 변형 | 승인 조건 안의 배치 탐색 |
| 스테인드글라스 | 조각 분할·병합 | 공유선·재료 대안 탐색 |

이는 **후속 개발 계획**이며 오늘 배포한 기능이 아니다. 실험 기능은 별도 experimental prerelease와 명시적 capability로 제공하고, 후보 생성·비교·검증·확정을 외부 Agent가 조합하게 한다. 여러 기능이 같은 도메인 상태와 결과 참조를 사용하도록 발전시킨다. [30개 후보와 검증·배포 원칙](experimental-roadmap.ko.md)

다음 평가에서는 기능 유용성과 발견 경로를 별도로 다룬다. 새 기능이 기존에 못 하던 과제를 해결하는지, 계약만 읽은 Agent가 다른 연산과 연결하는지 확인한다. 동시에 외부 목록의 실제 등재·색인, 과제 검색에서의 노출, 노출된 뒤의 비교 선택을 구분해 기록한다.

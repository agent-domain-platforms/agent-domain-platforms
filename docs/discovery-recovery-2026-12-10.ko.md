# 12월 10일: Agent 발견 경로 개선과 재검증

새 작업별 웹 페이지와 설치 가능한 Skill을 공개했다. 그러나 검색어를 자유롭게 고른 세 조건의 시험은 각각 5개 분야 모두 우리 플랫폼을 후보로 발견하지 못했다. 별도로, 앞선 Agent가 사용한 직조 검색어를 올바르게 실행하는 경로에서는 새 Agent가 두 후보 중 `adp-weaving`을 선택했다. 이 결과는 **검색어를 제공한 경로 검증**이며, 자발적 발견이나 외부 채택으로 집계하지 않는다.

## 실제로 바꾼 유입 경로

| 변경 | 공개 결과 |
| --- | --- |
| 프로젝트 이름 대신 작업·입력·출력을 앞세운 안내 | [작업 포털](https://agent-domain-platforms.github.io/agent-domain-platforms/)과 출판·직조·의복·라벨·스테인드글라스의 5개 HTML 작업 페이지 |
| 검색에서 비교·설치로 이어지는 안내 | [발견·비교·설치 가이드](https://agent-domain-platforms.github.io/agent-domain-platforms/discovery/) |
| Agent가 읽는 계약과 정확한 배포 파일 연결 | [JSON 카탈로그](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json), 지원·제외 범위, 런타임, 버전별 capability, URL·SHA-256·설치 인자 |
| Agent 호스트에서 재사용하는 운영 안내 | 5개 `SKILL.md`, [고정된 skills-v0.1.0 릴리스](https://github.com/agent-domain-platforms/agent-domain-platforms/releases/tag/skills-v0.1.0), preview와 프로젝트 범위 설치 경로 |
| 검색 후보에 포함될 설명 개선 | 저장소 description·topics·homepage와 조직 프로필 갱신. 마지막 설명은 실제 검색에 나온 `stained glass design`, `parametric sewing pattern`, 제한된 `PDF typesetting` 표현을 반영 |
| 크롤러가 읽을 수 있는 문서 | 정적 HTML, canonical, 구조화 데이터, [sitemap](https://agent-domain-platforms.github.io/agent-domain-platforms/sitemap.xml), [일반 텍스트 색인](https://agent-domain-platforms.github.io/agent-domain-platforms/llms.txt) |

Skill은 도메인 플랫폼의 선택과 사용을 돕는 진입점이다. 플랫폼의 여러 작업을 조합하는 구조를 단일 작업 도구로 바꾼 것이 아니다. 이번 변경으로 패키지 기능이나 지원 입력 범위를 넓히지 않았으며, 기존 alpha 배포 파일을 바꾸지 않았다.

## 발견 실패 원인: 확인한 사실과 남은 불확실성

1. **검색 명령이 의도와 다르게 실행된 경우가 있었다.** GitHub CLI 2.106.1은 여러 단어를 하나의 인자로 전달하면 구문 검색을 한다. 첫 GitHub 보조 시험 중 네 분야가 이 형태를 사용했다. 같은 시점의 `"weaving WIF drawdown"` 한 인자는 0건, 세 인자는 2건을 반환했고 두 번째가 우리 저장소였다. 메타데이터 누락만으로 이전 실패를 설명하면 부정확하다. [버전별 CLI 예제](https://github.com/cli/cli/blob/v2.106.1/pkg/cmd/search/repos/repos.go)
2. **자유 검색의 단어와 상위 결과 경쟁도 문제다.** 문법을 고친 새 시험에서도 넓은 `weaving WIF`, `sewing pattern parametric` 등의 검색은 기존 도구가 상위 결과를 차지했다. 출판·라벨 Agent는 Typst·Inkscape·PDF·barcode 같은 구성요소부터 찾았다. 우리 플랫폼을 검토한 뒤 거절한 결과와 구분해야 한다. 기본 저장소 검색에는 README가 포함되지 않으며, 포함 옵션을 쓰면 후보 집합과 순위도 달라진다. [GitHub 검색 필드](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories)
3. **GitHub Skill 검색의 후보 수집이 불완전했다.** `skills/<name>/SKILL.md` 경로는 지원된다. 그러나 REST 코드 검색은 우리 저장소의 Skill과 이미 존재하는 README 모두에 0건과 `incomplete_results: true`를 반환했다. 동일한 경로를 가진 `cli/cli` 대조 검색은 완전한 결과 19건이었다. CLI가 후보를 필터링하기 전 단계의 문제이며, 근본 원인이나 복구 시간을 확인한 것은 아니다. 별도 manifest나 재출판이 필요하다는 근거도 없다. [지원 경로](https://github.com/cli/cli/blob/v2.106.1/internal/skills/discovery/discovery.go#L466-L482) · [검색 구현](https://github.com/cli/cli/blob/v2.106.1/pkg/cmd/skills/search/search.go#L728-L815) · [불완전한 결과의 의미](https://docs.github.com/en/rest/search/search#timeouts-and-incomplete-results)
4. **설치 가능과 검색 노출은 별개였다.** GitHub CLI와 skills.sh CLI 모두 5개 Skill을 설치했으며, 설치 파일의 원본 일치를 확인했다. skills.sh의 19:15 KST 확인에서는 소유자별 정확한 이름 5개와 소유자 제한 없는 직조 관련 검색 6개 모두 우리 저장소를 반환하지 않았다. 관리자가 수행한 설치 1건을 채택 수로 계산하지 않는다. 직접 상세 URL의 HTTP 200도 검색 목록 편입의 증거가 아니다. [skills.sh FAQ](https://skills.sh/docs/faq)

## 새 Agent의 발견·선택 결과

모든 시험은 `gpt-6.2-sol`의 새 문맥에서 수행했다. 5개 과제는 [기존 공개 과제](agent-discovery-tasks-2026-12-10.json)와 같고 제품 이름·소유자·URL은 제공하지 않았다. 각 조건은 시행 전에 공개한 [프로토콜과 변경 기록](discovery-recovery-protocol.json)을 따른다.

| 조건 | 우리 플랫폼이 검색 결과에 나타난 분야 | 선택한 분야 | 해석 |
| --- | ---: | ---: | --- |
| GitHub·웹 경로 제공, 검색 방법 자유 | 0/5 | 0/5 | 다중 단어 인자의 구문 검색 문제 포함. 실패를 삭제하지 않음 |
| 일반 공개 웹 검색 | 0/5 | 0/5 | 작업별 페이지 배포 후에도 이 시점의 자유 웹 발견은 확인하지 못함 |
| GitHub 검색 1회 이상 + 올바른 문법 안내, 검색어 자유 | 0/5 | 0/5 | 앞선 실패를 보고 추가한 적응형 조건. 첫 시험을 대체하지 않음 |
| 직조 검색어를 제공한 별도 경로 확인 | 1/1 | 1/1 | 알려진 작동 경로 검증. 위 세 조건 및 자발적 발견률에서 제외 |

일반 웹 조건은 20개 질의와 보고된 웹 도구 호출 36회였다. 마지막 자유 검색 조건은 19개 질의였다. [15개 시험의 질의·후보·선택·실패 기록](discovery-recovery-results-2026-12-10.json)은 최종 Agent 보고를 구조화한 전사본이며 전체 원시 도구 로그는 아니다. 병렬 질의의 순서는 제출 순서이고, 검색 도구가 합친 결과는 질의별 순위로 해석하지 않는다.

직조 경로 확인에는 첫 시험의 Agent가 스스로 골랐던 `weaving WIF drawdown`을 제공했다. 별도의 새 Agent가 직접 검색했고, 첫 번째 `steves165/weave-patterner`와 두 번째 우리 저장소를 비교했다. 공개 문서와 소스에서 메타데이터 보존·반복 경계 검사·실패 후보 복구를 확인한 뒤 `adp-weaving`을 선택했다. 관리자는 이 검색어로 우리 저장소가 나온다는 사실을 사전에 알고 있었다. 따라서 검색어 선정 자체를 검증한 시험은 아니다.

## 선택 이후 실제 사용

선택을 고정한 뒤 같은 Agent가 공개 alpha.3 wheel의 SHA-256을 manifest·체크섬 파일과 대조하고 새 Python 3.12 환경에 설치했다. 공개 합성 WIF 과제에서 경사 3번을 1번 축으로 옮긴 상태를 유지하면서, 위사 2번의 첫 허용 발판 값 1을 시험했다. 무한 float로 검증과 커밋이 거절됐고 기존 승인 리비전이 보존됐다. 같은 중간 후보에서 허용 대안 4로 바꾸자 양면·두 반복 축에서 최대 float 3을 통과했고 새 WIF를 저장했다.

별도 표준 라이브러리 파서로 실제 입력·출력과 drawdown·주기적 float를 다시 확인했다. 입력과 출력은 같은 1,035바이트이며 허용된 숫자 두 바이트만 달라졌다. 주석·색상·미지의 메타데이터·그 외 서식은 동일했다. 동일 export 요청 재전송은 같은 결과를 반환하면서 `replayed`만 `false`에서 `true`로 바뀌었다.

- [실행 결과](evidence/discovery-recovery/result.json) · [공개 다운로드 URL·해시](evidence/discovery-recovery/downloaded.json)
- [입력 WIF](evidence/discovery-recovery/before.wif) · [실제 출력 WIF](evidence/discovery-recovery/after.wif)
- [거절된 후보](evidence/discovery-recovery/rejected-verification.json) · [통과한 후보](evidence/discovery-recovery/accepted-verification.json)
- [명령·응답 기록](evidence/discovery-recovery/receipts.json): 개인 임시 경로만 치환한 구조화 전사본
- [별도 재검증 결과](evidence/discovery-recovery/coordinator-check.json) · [재현 스크립트](evidence/discovery-recovery/verify-evidence.py)

이로써 이 한 경로의 **검색 결과 노출 → 후보 비교·선택 → 공개 파일 설치 → 복합 편집·실패 복구 → 출력 확인**을 완료했다. 공개 예제와 문서가 과제에 겹치는 관리자 실행 시험이며 실제 고객 자료나 독립 사용자의 채택 증거는 아니다.

## 잘못된 선택 방지와 현재 결론

후보를 명시해서 실시한 별도 적합성 확인에서는 8축 WIF와 임의의 기존 PDF·여러 페이지 표 재편집을 각각 거절했다. 지원되는 4축 WIF·고정 A4 카드 예제로 바꾸어 성공으로 처리하지 않았다. 이 확인은 발견 시험에 포함하지 않는다.

작업 페이지·Skill·정확한 설치 파일·제약·검증 증거를 연결하는 공개 경로는 구현했고 10개 웹 URL의 익명 HTTP 200과 배포 내용 일치를 확인했다. 자유 검색으로 우리 플랫폼을 발견하는 문제는 아직 해결됐다고 말할 수 없다. 검색어를 제공한 직조 경로의 선택·실행 성공을 5개 플랫폼의 시장 채택으로 확대하지 않는다. 기존 외부 등록 제안의 승인 여부, 검색 인덱스의 상태, 독립 사용자의 채택은 각각 별도로 확인해야 한다.

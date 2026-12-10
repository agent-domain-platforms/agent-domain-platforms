# 검색어 힌트 없는 발견 경로 개선

목표는 Agent가 과제만 보고 검색어와 후보를 정해 플랫폼을 발견하고 선택하는 것이다. 이전의 검색어 제공 직조 시험은 이 목표의 성공으로 계산하지 않는다.

**12월 10일 19:59 KST에 시작한 새 시험에서도 발견 기록 0/5, 검토 0/5, 선택 0/5였다. 목표는 아직 달성하지 못했다.** 이번 변경으로 공개 소스와 검색 가능한 진입점은 늘었지만, 자유 검색의 후보 진입은 확인하지 못했다. 결과가 나쁜 Agent를 교체하거나 검색어를 추가로 제공하지 않았다.

## 힌트 없는 재시험 결과

| 분야 | Agent가 선택한 경로 | 우리 플랫폼 발견·검토·선택 |
| --- | --- | --- |
| 출판 | ReportLab + 직접 작성할 Python 작업 코드 | 모두 0 |
| 직조 | weaveDraft + WIF 보존·반복 float·재시도 처리 코드 | 모두 0 |
| 의복 패턴 | FreeSewing Sandy + 봉제선·geometry·revision 처리 코드 | 모두 0 |
| 패키징 라벨 | ElementTree·Inkscape·PyMuPDF·ZXing-C++ + 작업 코드 | 모두 0 |
| 스테인드글라스 | ElementTree·ezdxf + 이음선·재료 처리 코드 | 모두 0 |

5개 새 Agent가 합계 20개 검색어와 보고된 공개 도구 호출 34회를 사용했다. 모두 문서 기반의 선택이며 이번 시험에서는 설치·실행을 하지 않았다. 표의 대안 조합이 실제 과제를 완료했다고 주장하지 않는다. [20개 검색어·후보·선택·오류·한계](unassisted-discovery-results-2026-12-10.json)

각 Agent의 첫 검색어에 기존 도구 이름이 들어 있었다. 출판은 ReportLab·Scribus·Typst·WeasyPrint의 문서를, 라벨은 Inkscape·PyMuPDF·ZXing의 문서를 먼저 검색했다. 직조·의복·스테인드글라스도 각각 기존 도구 이름으로 검색을 시작했다. **검색 전에 익숙한 구성요소를 후보로 정하고 부족한 도메인 작업을 직접 구현하려는 경로**가 관측됐다. 우리 플랫폼을 비교한 뒤 기능·설치·신뢰성 때문에 거절한 사례는 없다. 발견되지 않은 원인을 기능 부족이나 선호도 패배로 단정할 수 없다.

공개 JSON은 Agent의 최종 보고서를 취합한 기록이며 전체 원시 검색 응답은 아니다. 따라서 0/5는 기록에서 확인된 노출·검토·선택의 수치다. 한 분야당 1회인 작은 합성 과제 표본이며 시장 점유율이나 전체 Agent 행동을 추정하지 않는다.

## 추가로 확인한 누락 원인

- **후보 검색 단계의 누락이다.** 이전 15개 시험에서 우리 플랫폼을 검토한 뒤 거절한 것이 아니라, 반환된 후보에서 발견하지 못했다. 검색어에는 도메인 용어와 기존 구성요소 이름이 섞여 있었다. Typst·Inkscape·barcode·DXF 같은 구성요소를 찾는 Agent를 대상으로 범용 기능을 주장할 근거는 없다.
- **검색 가능한 단위가 다섯 도메인과 맞지 않았다.** 기본 GitHub 저장소 검색은 이름·설명·topics를 검색한다. 일반적인 이름 하나와 짧은 설명에 다섯 분야를 담으면 각 분야의 소스·계약·예제가 같은 검색 단위로 드러나지 않는다. README 검색은 별도 옵션이며, 중첩된 Skill과 capability 파일은 다른 검색 경로다. [GitHub 검색 필드](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories)
- **HTTP 접근, 검색 노출, Agent 도구의 문서 접근은 서로 달랐다.** 정적 페이지에는 확인된 robots 차단이나 noindex가 없고, canonical과 사이트맵도 정상이다. 그럼에도 이름·URL·정확한 제목 검색에서 결과가 없었다. 특정 검색엔진의 전체 색인 상태를 확인한 것은 아니다.
- **웹 도구의 접근 차이도 관측했다.** 19:51 KST 진단에서 조직 루트와 직조 작업 페이지의 직접 열기는 `URL … is not accessible via this tool`로 실패했다. 새 GitHub 직조 저장소와 기존 비교 저장소는 열렸고, 새 저장소의 실제 homepage 링크를 클릭하면 동일한 직조 작업 페이지가 열렸다. 직접 열기 오류의 원인은 불명이며, 한 번의 성공이 항상 접근 가능하다는 뜻은 아니다.

## 공개한 변경

| 도메인 | 실제 소스 배포 저장소 |
| --- | --- |
| 출판 | [publishing-pdf](https://github.com/agent-domain-platforms/publishing-pdf) |
| 직조 | [weaving-wif](https://github.com/agent-domain-platforms/weaving-wif) |
| 의복 패턴 | [garment-patterns](https://github.com/agent-domain-platforms/garment-patterns) |
| 패키징 라벨 | [packaging-labels](https://github.com/agent-domain-platforms/packaging-labels) |
| 스테인드글라스 | [stained-glass-design](https://github.com/agent-domain-platforms/stained-glass-design) |

각 저장소에는 해당 배포 버전의 코드·테스트·예제·라이선스·capability·설치 안내가 들어 있다. 같은 프로젝트의 생성된 배포본이며, 별도 제품이나 독립 채택으로 세지 않는다. 원본 모노레포에서 기여와 버전을 관리한다. [고정된 원본·배포 커밋](../domain-distributions.json) · [재생성과 유지 방법](domain-distributions.md)

다섯 공개 소스 아카이브의 145개 파일을 익명으로 내려받아 원본 및 생성본과 대조했다. Python 네 패키지는 별도 환경에서 wheel을 빌드·설치한 뒤 CLI capability를 확인했다. 의복 패키지는 독립 소스에서 npm pack과 포함 파일·버전·실행 진입점을 확인했다. 이 의복 검사는 새 환경에서의 런타임 실행이나 전체 작업 재검증을 뜻하지 않는다.

[조직 홈페이지](https://agent-domain-platforms.github.io/)는 분야별 소스와 기존 작업 안내를 연결한다. 루트 robots.txt에서 조직 및 프로젝트 사이트맵을 안내하고, 작업 포털·JSON 카탈로그·조직 프로필에도 분야별 저장소를 연결했다. 이전 robots.txt의 404는 크롤링 금지 상태가 아니었다. 사이트맵 안내를 새로 제공한 것이며, 이를 색인 완료로 표현하지 않는다. [Google의 robots 규칙](https://developers.google.com/crawling/docs/robots-txt/robots-txt-spec)

프로젝트·조직의 공개 URL 14개는 19:49:27 KST에 익명 HTTP 200과 정확한 배포 바이트를 확인했다. 원본 커밋 `29a82c0`의 [Windows·Ubuntu CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48528710521)도 통과했다. [배포·빌드 확인 기록](unassisted-discovery-deployment-evidence-2026-12-10.json)

## 진단과 실제 발견 시험의 구분

19:53 KST에 관리자가 기존 Agent의 검색어를 재실행했을 때, 기본 GitHub 저장소 검색에서 `weaving WIF`는 새 직조 저장소를 4번째, `stained glass design`은 새 스테인드글라스 저장소를 2번째로 반환했다. `sewing pattern parametric` 상위 10개에는 우리 저장소가 없었다. 이는 해당 시점·경로·검색어에서의 노출이며 **Agent가 스스로 발견하거나 선택한 결과가 아니다.** 같은 조건의 사전 측정이 없으므로 순위 상승으로 표현하지 않는다. 검색어·순위·후보를 재시험 Agent에게 전달하지 않았다.

[재시험 프로토콜](unassisted-discovery-protocol-2026-12-10.json)은 과제 5개를 그대로 유지하고, 각기 새 `gpt-6.2-sol` 문맥에 중립적인 공개 자료 조사 지시만 제공한다. 검색어·제품명·소유자·URL·추천 경로·이전 결과를 주지 않는다. 검색어 4개·공개 검색/문서 호출 8회의 예산을 유지하며, 이전 웹 전용 조건에서 사용 가능한 공개 검색 도구의 선택은 자유롭게 넓혔다.

공개 경로 확인 후 10분인 19:59:27 KST를 코호트의 최초 시작 가능 시점으로 고정했고, 실제 시작 기록은 19:59:46 KST다. 검색 진단 결과가 좋을 때까지 지연하거나 실패 Agent를 교체하지 않았다. 시험 중 공개 진입점을 변경하지 않았다. 발견·검토·선택은 별도 기록하고, 공개 시점과 검색 환경의 차이 때문에 단순한 전후 인과 효과로 해석하지 않는다.

## 남은 병목과 다음 개입 기준

- **웹 검색의 후보 진입이 남아 있다.** 기본 GitHub 검색에서 일부 노출되더라도 모든 시험 Agent가 실제로 사용한 웹 검색의 노출은 확인되지 않았다. 직접 접속, 사이트맵, Skill 파일, 설치 성공을 색인 또는 발견 성공으로 대신 세지 않는다. 공개 직후 한 번의 시험으로 장기 노출 효과를 판단하지도 않는다.
- **Agent가 이미 찾는 기존 도구의 생태계와 연결해야 한다.** 다음 개입은 검증된 FreeSewing Sandy·Typst 등의 실제 연동 예제, 기존 도구와 맡는 역할의 차이를 설명하는 재현 가능한 문서, 적합한 upstream 예제·확장 목록으로 제한한다. 기존 도구 이름을 무관하게 붙이거나 지원하지 않는 입력을 주장하지 않는다. 이 경로의 외부 노출·채택은 아직 검증하지 않았다.
- **조건이 달라진 뒤에도 같은 무힌트 기준으로 측정한다.** 검색 결과에 실제 페이지가 나타나거나 적합한 외부 유입 링크가 공개되는 등 관측 가능한 변화가 있으면, 별도 시점의 시험으로 기록한다. 기존 0/5는 유지하며, Agent에게 검색어·경로를 주거나 실패를 성공할 때까지 교체하지 않는다. 이번 턴에서 추가 예약·백그라운드 감시는 설정하지 않았다.

## 검색엔진 제출의 제한

IndexNow 제출 도구는 작성·검증했지만 제출은 하지 않았다. 공개 소유권 확인 파일을 준비하는 명령이 자동 승인 검토에서 “정책에 의해 차단됨”으로 거절됐고 더 구체적인 사유는 제공되지 않았다. 해당 경로를 재시도하지 않았으며, 제출 완료나 검색엔진 색인 완료로 집계하지 않는다.

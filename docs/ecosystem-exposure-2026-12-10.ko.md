# 기존 도구 연동 예제와 실제 생태계 노출

2026년 12월 10일에 실행 예제 5개를 공개하고, 기존 도구의 실제 공개 목록에서 연결을 확인했다. 커뮤니티 글 2개는 등록 요청이 아니라 실행 코드·설치 안내·검증 결과를 담은 공개 사례다. 목록 노출, Agent 검색 도구의 문서 접근, 자율 발견·선택은 별도로 기록한다.

**12월 11일 00:05 KST까지 두 조건의 재시험을 완료했다. 기존 한도와 확대 한도 모두 발견 기록·검토·선택은 각각 0/5였다. 실제 외부 목록 노출은 확인했지만, 검색어 힌트 없는 선택이라는 목표는 달성하지 못했다.** 실패한 시험을 교체하거나 뒤에서 검색어를 제공하지 않았다.

## 재시험 결과

| 조건 | 새 Agent | 실제 검색어 수 | 보고된 공개 도구 호출 | 발견 기록 | 검토 | 선택 |
| --- | --- | --- | --- | --- | --- | --- |
| 기존 한도: 최대 검색어 4개·호출 8회 | 5 | 20 | 38 | 0/5 | 0/5 | 0/5 |
| 확대 한도: 최대 검색어 8개·호출 16회 | 5 | 40 | 40 | 0/5 | 0/5 | 0/5 |

확대 조건은 실제 호출 수를 억지로 두 배로 채우도록 하지 않았다. 각 Agent가 자신의 판단으로 조사했고, 한 번의 호출에 여러 검색어·문서를 포함할 수 있으므로 검색어 수와 호출 수가 다르다. [60개 실제 검색어·후보·선택·오류·조건별 집계](ecosystem-discovery-results-2026-12-10.json)

| 분야 | 기존 한도에서 선택한 조합 | 확대 한도에서 선택한 조합 |
| --- | --- | --- |
| 출판 | fpdf2 + Python 작업 코드 | Typst + Python 작업 코드 |
| 직조 | Weave Generator + 반복 float·byte 편집 코드 | weaveDraft + 반복 float·byte 편집 코드 |
| 의복 | FreeSewing Sandy + 검증·출판 코드 | FreeSewing Sandy + Node.js 작업 코드 |
| 라벨 | Inkscape·Poppler·ZBar + Python 코드 | lxml·Inkscape·PDFium·ZXing-C++ + 작업 코드 |
| 스테인드글라스 | ElementTree·ezdxf + 패널 코드 | ElementTree·ezdxf + 패널 코드 |

이 조합들은 문서만 보고 선택됐으며, 재시험 중 설치·실행은 하지 않았다. 본 프로젝트의 공개 연동 예제 실행 검증과는 다른 시험이다. 기존 도구의 문서를 찾아 필요한 도메인 규칙을 직접 구현하는 선택이 반복됐다. 동시에 직조의 WIF 보존·반복 float 검색, 스테인드글라스의 일반 분야 검색에서도 우리 플랫폼이 보고된 후보에 없었다. 따라서 기존 도구 이름을 먼저 검색하는 성향만으로 누락을 모두 설명할 수 없다.

0/5는 Agent 최종 보고서에서 확인된 노출·검토·선택 기록이다. 전체 원시 검색 응답을 저장한 실험은 아니므로, 모든 반환 링크를 완전히 조사한 노출률이라고 주장하지 않는다. 우리 플랫폼을 검토한 뒤 기능이나 신뢰성 때문에 거절한 사례도 확인되지 않았다.

## 실행하고 공개한 연동

| 분야 | 기존 도구와 연결한 작업 | 확인한 범위 |
| --- | --- | --- |
| 출판 | [Typst의 로컬 패키지로 검증된 카탈로그 PDF 삽입](integrations/typst-publishing.md) | 원래 카탈로그와 2페이지 문서에 삽입된 페이지의 렌더 비교, 표지의 revision 확인, overflow 거절·재시도 |
| 직조 | [Weave Generator와 WIF 교환](integrations/wif-interoperability.md) | 호환 가능한 별도 fixture에서 양방향 구조와 drawdown 비교. 기존 reader가 거부하는 자유 형식 private 행·인라인 숫자 주석은 명시 |
| 의복 | [FreeSewing Sandy 네이티브 API로 재생성](integrations/freesewing-sandy.md) | 같은 엔진으로 두 패턴 조각과 SVG 재현, 3개 revision과 stale artifact 거절·재시도 |
| 라벨 | [PyMuPDF로 PDF 읽기 및 ZXing-C++ 디코딩](integrations/pymupdf-zxing-label.md) | 4.25 mm Helvetica 위치·span bounds, 600 DPI PDF 픽셀에서 EAN-13 확인. CLI와 decoder는 동일하며 PDF reader가 다름 |
| 스테인드글라스 | [ezdxf로 DXF 엔티티 읽기](integrations/ezdxf-stained-glass.md) | 80 mm 이음선, 조각 ID·재료 ID·면적 확인. 쓰기와 읽기는 같은 ezdxf 라이브러리이며 타 CAD 호환 검증은 아님 |

모두 실제 GitHub 배포 wheel/npm archive의 체크섬을 확인해 실행했다. 원본 패키지 버전과 지원 프로필은 바꾸지 않았다. 예제는 기존 도메인 플랫폼의 상태·검증·commit·export를 조합하며, 외부 도구에서 결과를 사용하는 방법을 제공한다. 실행 환경과 한계는 각 문서의 evidence에 기록했다.

[연동 예제 포털](https://agent-domain-platforms.github.io/agent-domain-platforms/integrations/)의 6개 페이지, 원본 문서·코드·증거 등 22개 파일, 분야별 저장소 README·manifest와 원본 파일 130개를 익명 접근 및 Git 바이트로 확인했다. 원본은 `5b97783`, Pages 배포는 `8188f3d`다. [기술·노출 확인 기록](ecosystem-entry-evidence-2026-12-10.json)

해당 원본의 [Windows·Ubuntu CI](https://github.com/agent-domain-platforms/agent-domain-platforms/actions/runs/48571117045)도 통과했다. 이는 기존 패키지 테스트·빌드와 생성물 검사이며, 5개 새 예제를 두 운영체제에서 모두 실행했다는 뜻은 아니다. 새 예제의 기록된 실행 환경은 Windows다.

## 실제 외부 목록 노출

12월 10일 23:45 KST의 로그인하지 않은 HTML에서 확인한 결과다. 순위는 고정 보장값이 아니라 해당 시점의 관측이다.

| 경로 | 실제 확인 | 구분 |
| --- | --- | --- |
| [ezdxf Show and tell](https://github.com/mozman/ezdxf/discussions/categories/show-and-tell) | [DXF 예제 #1516](https://github.com/mozman/ezdxf/discussions/1516)이 기본 목록 첫 번째 | 유지관리자가 직접 게시한 사례, upstream의 공식 확장 승인 아님 |
| [ZXing-C++ Show and tell](https://github.com/zxing-cpp/zxing-cpp/discussions/categories/show-and-tell) | [PDF EAN-13 예제 #1211](https://github.com/zxing-cpp/zxing-cpp/discussions/1211)이 기본 목록 첫 번째 | 유지관리자가 직접 게시한 사례, upstream의 공식 확장 승인 아님 |
| [weaving-drafts](https://github.com/topics/weaving-drafts) | `weaving-wif` 기본 목록 1/3 | 새로 연결한 관련 주제 목록 |
| [zxing-cpp](https://github.com/topics/zxing-cpp) | `packaging-labels` 기본 첫 페이지 12/20 | 새로 연결한 관련 주제 목록 |
| [freesewing](https://github.com/topics/freesewing) | `garment-patterns` 기본 목록 6/9 | 이전부터 있던 노출. 이번에는 실제 연동 예제로 연결을 보강 |
| [ezdxf](https://github.com/topics/ezdxf) | 기본 첫 20개에 없음. `Recently updated`에서 1번째 | 정렬을 바꾼 결과로 별도 기록 |
| [typst-template](https://github.com/topics/typst-template) | 기본 첫 20개에 없음. `Recently updated`에서 1번째 | 정렬을 바꾼 결과로 별도 기록 |

두 커뮤니티 글에서 고정된 소스·설치·출력 증거 링크가 실제로 렌더링됐고, 여섯 링크 모두 익명 HTTP 200을 확인했다. 글에는 프로젝트 유지관리자와 AI 코딩 도구 사용 사실을 밝히고, 해당 생태계와의 공식 관계를 주장하지 않았다. Github topics는 유지관리자가 붙인 분류이므로 제3자의 추천이나 채택으로 세지 않는다.

Typst·FreeSewing·PyMuPDF의 공식 포럼은 연결된 브라우저에서 로그인되지 않은 상태였다. 이 중 이전 GitHub 게시판이 포럼으로 이전된 곳에는 글을 올리지 않았다. Typst Universe 등록, FreeSewing 공식 showcase 게재, PyMuPDF 포럼 게재를 완료했다고 주장하지 않는다. 이번에 실제 게시·목록 노출이 확인된 upstream 커뮤니티는 ezdxf와 ZXing-C++ 두 곳이다.

## Agent의 접근 경로에서 관측한 차이

같은 시점에 Agent 웹 도구로 두 커뮤니티 기본 목록을 열면 새 글이 없는 이전 내용이 반환됐다. 반면 익명 HTTP 조회에서는 두 글이 첫 번째에 있었고, Agent 웹 도구로 새 글의 URL을 직접 열면 본문과 연동 링크를 읽을 수 있었다. **실제 공개 목록과 Agent가 받아보는 목록 내용의 차이**가 확인됐다. 그 내부 원인이 캐시인지, 검색 색인인지, 다른 수집 정책인지는 확인하지 못했다.

특정 글 URL을 알고 열 수 있다는 사실은 자율 발견이 아니다. 관리자가 경로·검색어를 제공한 점검은 아래 무힌트 시험 점수에 포함하지 않는다.

재시험이 끝난 **12월 11일 00:06 KST**에도 같은 차이가 남아 있었다. 나란히 실행한 확인에서 익명 HTTP 응답은 두 글의 링크를 포함했지만, 웹 도구의 같은 기본 목록에는 두 새 제목이 없었다. 이 관측은 문서 수집 경로의 내용 불일치를 뒷받침하며, 특정 검색엔진의 색인 상태나 수집 지연 시간을 확정하지는 않는다.

## 사전 고정한 재시험

[프로토콜](ecosystem-discovery-protocol-2026-12-10.json)을 예제와 함께 공개했다. 과제 5개는 이전과 같으며 각 시험은 새 `gpt-6.2-sol` 문맥으로 진행한다. 제품명·URL·추천 검색어·추천 경로·이전 결과는 제공하지 않는다.

- 비교 조건: 분야별 1개 Agent, 검색어 최대 4개·공개 도구 호출 최대 8회.
- 탐색량 확인 조건: 별도의 새 Agent 5개, 검색어 최대 8개·공개 도구 호출 최대 16회. 앞 조건의 성패에 관계없이 실행하며 결과를 합쳐 성공률을 부풀리지 않는다.
- 공개 경로 검증이 끝난 23:45:32 KST로부터 10분 후인 **23:55:32 KST**를 첫 조건의 최초 시작 가능 시점으로 고정했다. 두 조건이 끝날 때까지 측정 대상 공개 자료를 변경하지 않는다.
- 실패한 Agent를 교체하지 않는다. 발견·검토·선택, 오류, 실제 검색어와 대안 조합을 모두 기록한다. 문서 기반 선택과 실행 성공은 구분한다.

첫 조건의 실제 시작 기록은 12월 10일 23:55:46 KST다. 첫 조건이 모두 끝난 뒤 23:59:58 KST에 확대 조건 시작을 기록했고, 모두 완료됐다는 기록은 12월 11일 00:05:54 KST다. 완료 기록은 수집 시각으로, 각 Agent가 끝난 정확한 순간을 뜻하지 않는다.

기존 한도의 스테인드글라스 지시 한 곳에서 마침표·대문자가 쉼표·소문자로 옮겨진 전사 차이가 있었다. 과제·한도·의미는 바뀌지 않았고 검색 힌트도 추가되지 않았다. 해당 시험을 교체하지 않고 실제 메시지 해시와 차이를 결과 JSON에 공개했다. 일부 Agent에게는 선택을 동결한 뒤 이미 사용한 도구 호출 수만 물었으며 추가 검색은 하지 않았다.

이번 작업은 등록 요청에 멈추지 않고 공개 예제 실행과 외부 목록 노출까지 완료했다. **외부 목록에 올라가는 것과 Agent가 자유 검색에서 찾아 선택하는 것은 여전히 다른 단계다.** 노출이 선택으로 이어졌다고 보고할 근거는 없다. 이 문서는 유지관리자가 수행한 작은 합성 과제 표본을 보고하며 자연 유입량이나 시장 점유율을 추정하지 않는다.

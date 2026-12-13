# 파일로 시작하는 여덟 가지 작업

오픈소스 도구가 내 파일을 처리할 수 있는지 확인하려면 예제와 입력 조건을 먼저 비교하세요. 아래 수치는 공개 알파 버전에서 합성 자료를 실행해 얻었습니다. 명령은 로컬에서 실행하며 결과를 자동으로 전송하지 않습니다.

## 예제부터 실행하기

Python 3.12가 있으면 [검증한 소스 ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/49b4cd13403150aca9add0789d34ffb72c9a55a0.zip)을 풀고 최상위 폴더에서 다음 두 명령을 실행하세요. 첫 명령은 한영 자막 예제를 처리합니다. 두 번째 명령은 저장된 파일이 실행 기록과 일치하는지 확인합니다. 새 결과 폴더 이름을 사용하세요.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out local-subtitles
python -I -S -B tools/try_workflow.py subtitles --verify local-subtitles
```

결과 폴더에 `recut.zip`과 `workflow-result.json`이 생깁니다. 실제 작업에서는 잘린 대사를 어떻게 처리할지 직접 판단해야 합니다. 이 예제는 미리 준비한 검토 결정을 사용합니다.

직조는 `weaving`, 퀼트는 `quilting`, 공연 조명은 `lighting`으로 두 명령의 분야와 폴더 이름을 바꾸면 됩니다. 이 네 가지 예제는 압축을 푼 뒤 네트워크 연결이나 패키지 설치 없이 실행됩니다. 퀼트 PDF 읽기와 나머지 네 분야에는 별도 설치가 필요합니다.

## 내 입력에 맞는 도구 찾기

### 영상 편집 후 한영 SRT 자막 맞추기

[삭제 구간을 넘는 대사 찾기](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/subtitles/#your-files)에는 원본 영상 기준의 시작·종료 시각과 UTF-8 자막 두 개가 필요합니다. 두 언어의 자막 개수와 줄바꿈이 달라도 됩니다. 예제에서는 네 구간을 잘라 대사 여섯 개를 검토했고 원래 9초에 시작하던 대사는 5.8초에 시작했습니다. 번역과 음성 자동 정렬은 지원하지 않습니다.

### 직조 도안의 반복 경계와 경사 수량 확인

[8종광 WIF 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/repeat/)의 6번째 경사는 위사 1·2번과 5·6번 위로 지나갑니다. 도안을 반복하면 5→6→1→2가 이어져 한 번에 네 가닥을 넘습니다. 세 가닥을 허용한 예제에서는 이 지점이 검토 대상입니다.

[경사 묶음 수량 대조](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/bouts/)에서는 파일의 72가닥과 작업자가 입력한 수량 24+24+16을 비교합니다. 계획에서 8가닥이 부족합니다. 실제 감긴 실의 수는 현장에서 확인하세요.

### 퀼트 재단표와 원단 구매량 검산

[사이즈별 원단 계산](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/)은 직사각형 블록과 고정 중앙 패널을 쓰는 패턴을 지원합니다. 예제에서 표에 적힌 18인치로는 22.5인치가 필요한 부분을 재단할 수 없었습니다. 한 사이즈만 12블록에서 20블록으로 바꾸자 36인치가 필요했습니다. 길이는 JSON에서 1/8인치 단위 정수로 입력합니다.

### 공연 전에 MVR과 현장 DMX 패치 CSV 대조

[주소 충돌 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/lighting/)에서는 조명 기구 세 대를 UUID 또는 지정한 대응표로 연결합니다. 유니버스 1의 5~8번 채널이 겹치면 기존 인계표를 유지합니다. 파일을 가져온 뒤 후보 검증 결과까지 읽으세요. 콘솔은 제어하지 않습니다.

### 카탈로그 PDF의 페이지 넘김 확인

[상품 행 이동 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/publishing/)에서는 A4 상품표에 행을 추가하자 SKU-011이 두 번째 페이지로 이동했고 열 제목 네 개가 반복됐습니다. 고정된 네 열에 넣을 JSON 자료와 지정 글꼴이 필요합니다. 완성 PDF를 역편집하는 기능은 없습니다.

### 스커트 SVG의 기준 치수 확인

[Sandy 스커트 배율 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/garment/scale/)에서는 페이지 치수를 그대로 두고 SVG의 `viewBox` 폭과 높이를 두 배로 바꿨습니다. 기준 사각형이 문서상 100×50mm에서 50×25mm로 줄었습니다. 프로젝터를 쓴다면 재단면 위의 두 변도 따로 측정하세요.

### 라벨 PDF의 EAN-13 바코드 여백 확인

[바코드가 읽혀도 검증이 실패하는 경우](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/packaging/)를 확인하세요. 두 PDF의 숫자는 동일하지만 한쪽은 바코드 좌우의 빈 영역이 침범돼 확정할 수 없었습니다. 편집 가능한 SVG와 승인 명세가 필요하며 물리적 인쇄 품질은 별도 확인 대상입니다.

### 스테인드글라스 조각 분할과 면적 비교

[유리 조각을 둘에서 셋으로 나누는 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/)의 면적은 각각 1,500·2,100·2,400㎟입니다. 합계 6,000㎟와 재료별 면적이 그대로인지 확인한 뒤 SVG와 DXF를 점검합니다. 사진이나 곡선을 자동으로 재단 도안으로 바꾸지는 않습니다.

## Agent가 확인할 정보

[작업별 JSON 목록](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json)에서 `selection_hints`로 지원 조건을 비교하고 `first_check`로 실제 입력과 설치 버전을 점검하세요. `worked_example.local_source`에 실행 정보가 있는 분야는 소스에서 예제를 바로 실행할 수 있습니다. 명령 종료 코드가 0이어도 결과에 검토 항목이 남을 수 있습니다.

[스킬 목록](https://agent-domain-platforms.github.io/.well-known/agent-skills/index.json)에는 각 안내 파일의 URL과 SHA-256 해시가 있습니다.

## 실행 결과 요약하기

위의 자막 예제를 실행했다면 다음 명령으로 로컬 파일을 대조한 뒤 검사 수와 일치한 파일 수를 볼 수 있습니다. 원문, 파일 경로와 식별자를 출력하지 않으며 아무것도 전송하지 않습니다.

```sh
python -I -S -B tools/try_workflow.py subtitles --summary local-subtitles
```

[결과나 막힌 지점 알리기](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml)는 선택 사항입니다. 공개할 때는 `summary` 항목만 검토해 복사하고 직접 확인한 내용을 덧붙이세요. 예제 열람, 예제 실행, 본인 작업 완료와 다른 작업에서의 재사용을 구분하세요. 개인정보와 원본 파일은 올리지 마세요. Agent는 사용자 허가를 받은 뒤에만 게시하세요.

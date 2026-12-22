# 파일로 시작하는 여덟 가지 작업

오픈소스 도구가 내 파일을 처리할 수 있는지 확인하려면 예제와 입력 조건을 먼저 비교하세요. 아래 수치는 공개 알파 버전에서 합성 자료를 실행해 얻었습니다. 명령은 로컬에서 실행하며 결과를 자동으로 전송하지 않습니다.

## 예제부터 실행하기

Python 3.12에서 [검증한 소스 ZIP](https://github.com/agent-domain-platforms/agent-domain-platforms/archive/75f9f4181819ce3458e4986d39e1b14d608e95ab.zip)을 풀고 최상위 폴더에서 실행하세요. 분야 이름을 모를 때는 파일마다 확장자만 하나씩 적어 예제 후보를 찾을 수 있습니다.

```sh
python -I -S -B tools/try_workflow.py --match-inputs srt srt json
python -I -S -B tools/try_workflow.py --match-inputs wif json wif
```

SRT 파일 두 개와 편집 구간 JSON을 주면 한영 자막 예제가 나옵니다. `srt json`만 적으면 `missing_extensions`에 두 번째 `srt`가 표시됩니다. 실제 파일을 읽거나 도구를 자동으로 선택하지 않습니다.

`candidates`에는 여덟 입문 예제 중 일치하는 후보와 부족한 파일이 나옵니다. 이 목록이 비어 있어도 `workflows`를 확인하세요. 확장자와 파일 수가 정확히 맞는 추가 작업을 보여 줍니다. 두 번째 명령은 WIF 원본과 수정본을 JSON 승인 목록에 대조하는 작업을 찾습니다. `csv csv`로 가격 변경을 확인하려면 두 표를 변환하고 기준 리비전을 먼저 준비해야 합니다.

[최신 작업 목록](https://agent-domain-platforms.github.io/agent-domain-platforms/workflows.json)을 직접 읽을 때는 소문자 확장자를 정렬해 `+`로 연결하고 `by_file_set`에서 찾으세요. `svg`는 Sandy 도안의 기준 사각형 검사, `json+json`은 두 품목의 승인 명세에 적힌 바코드 중복 검사를 안내합니다. [조회 예제와 입력 조건](https://agent-domain-platforms.github.io/agent-domain-platforms/discovery/#look-up-an-exact-file-set)에서 후보별 제한을 확인하세요.

다음 두 명령은 한영 자막 예제를 실행하고 저장된 파일을 실행 기록과 대조합니다. 결과 폴더에는 새 이름을 쓰세요.

```sh
python -I -S -B tools/try_workflow.py subtitles --checkout --out local-subtitles
python -I -S -B tools/try_workflow.py subtitles --verify local-subtitles
```

결과 폴더에 `recut.zip`과 `workflow-result.json`이 생깁니다. 실제 작업에서는 잘린 대사를 어떻게 처리할지 직접 판단해야 합니다. 이 예제는 미리 준비한 검토 결정을 사용합니다.

직조는 `weaving`, 퀼트는 `quilting`, 공연 조명은 `lighting`으로 두 명령의 분야와 폴더 이름을 바꾸면 됩니다. 이 네 가지 예제는 압축을 푼 뒤 네트워크 연결이나 패키지 설치 없이 실행됩니다. 퀼트 PDF 읽기와 나머지 네 분야에는 별도 설치가 필요합니다.

## 내 입력에 맞는 도구 찾기

### 영상 편집 후 한영 SRT 자막 맞추기

[삭제 구간을 넘는 대사 찾기](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/subtitles/#your-files)에는 원본 영상 기준의 시작·종료 시각과 UTF-8 자막 두 개가 필요합니다. 두 언어의 자막 개수와 줄바꿈이 달라도 됩니다. 예제에서는 네 구간을 잘라 대사 여섯 개를 검토했고 원래 9초에 시작하던 대사는 5.8초에 시작했습니다. 번역과 음성 자동 정렬은 지원하지 않습니다.

[편집 후 자막 길이 경고](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/subtitles/cut-list/#comparison)는 잘라내기로 길이가 줄어든 대사에만 적용됩니다. 500ms가 남은 대사는 기준을 500ms로 두면 표시되지 않고 501ms로 두면 표시됩니다.

### 직조 도안의 반복 경계와 경사 수량 확인

[8종광 WIF 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/repeat/)의 6번째 경사는 위사 1·2번과 5·6번 위로 지나갑니다. 도안을 반복하면 5→6→1→2가 이어져 한 번에 네 가닥을 넘습니다. 세 가닥을 허용한 예제에서는 이 지점이 검토 대상입니다.

[경사 묶음 수량 대조](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/bouts/)에서는 파일의 72가닥과 작업자가 입력한 수량 24+24+16을 비교합니다. 계획에서 8가닥이 부족합니다. 실제 감긴 실의 수는 현장에서 확인하세요.

[8종광 WIF에서 승인한 수정만 반영됐는지 확인](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/weaving/repeat/#comparison)할 때는 `result.matches`를 보세요. 세 파일 모두 읽을 수 있지만 두 번째 위사의 발판 번호만 바꾼 파일 하나가 승인 내용과 일치합니다. 네 번째 경사의 색까지 달라진 파일에서는 52행 3열에서 첫 차이를 찾았습니다.

### 퀼트 재단표와 원단 구매량 검산

[사이즈별 원단 계산](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/)은 직사각형 블록과 고정 중앙 패널을 쓰는 패턴을 지원합니다. 예제에서 표에 적힌 18인치로는 22.5인치가 필요한 부분을 재단할 수 없었습니다. 한 사이즈만 12블록에서 20블록으로 바꾸자 36인치가 필요했습니다. 길이는 JSON에서 1/8인치 단위 정수로 입력합니다.

[고정 패널과 블록 원단의 폭 비교](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/quilting/fixed-center-panel/#comparison)에서는 8½인치 폭의 블록 20장을 재단합니다. 쓸 수 있는 폭이 17인치에서 16⅞인치로 줄면 한 줄에 두 장씩 놓던 블록을 한 장씩만 놓을 수 있습니다. 4½인치 단위로 사면 구매 길이가 67½인치에서 130½인치로 늘어납니다. 중앙 패널은 원단 폭이 16½인치에 못 미치면 지정 방향으로 한 장에 넣을 수 없습니다.

### 공연 전에 MVR과 현장 DMX 패치 CSV 대조

[주소 충돌 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/lighting/)에서는 조명 기구 세 대를 UUID 또는 지정한 대응표로 연결합니다. 유니버스 1의 5~8번 채널이 겹치면 기존 인계표를 유지합니다. 파일을 가져온 뒤 후보 검증 결과까지 읽으세요. 콘솔은 제어하지 않습니다.

[기구 한 대에 연속 9개 주소가 필요한 경우](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/lighting/gdtf-footprint/#comparison)에는 빈 주소의 합계보다 가장 긴 연속 구간을 확인하세요. 예제의 빈 주소 14개는 6개와 8개로 나뉘어 있습니다.

### 카탈로그 PDF의 페이지 넘김 확인

[상품 행 이동 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/publishing/)에서는 A4 상품표에 행을 추가하자 SKU-011이 두 번째 페이지로 이동했고 열 제목 네 개가 반복됐습니다. 고정된 네 열에 넣을 JSON 자료와 지정 글꼴이 필요합니다. 완성 PDF를 역편집하는 기능은 없습니다.

[두 CSV 가격표의 변경 셀 비교](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/publishing/csv-to-pdf/#comparison)에서는 상품 001의 가격이 001250에서 000995로 바뀌고 상품 002의 규격이 500 ml에서 550 ml로 바뀝니다. 앞자리 0을 유지하려면 가격을 문자열로 처리하세요. 행 순서가 달라졌을 때는 변경 건수를 0으로 처리하지 말고 상품 ID와 순서를 먼저 확인하세요.

### 스커트 SVG의 기준 치수 확인

[Sandy 스커트 배율 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/garment/scale/)에서는 페이지 치수를 그대로 두고 SVG의 `viewBox` 폭과 높이를 두 배로 바꿨습니다. 기준 사각형이 문서상 100×50mm에서 50×25mm로 줄었습니다. 프로젝터를 쓴다면 재단면 위의 두 변도 따로 측정하세요.

[서로 다른 SVG 변경을 구별하는 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/garment/scale/#comparison)에서 기준 상자의 크기가 같아도 내부 도형이 달라질 수 있는 이유를 확인하세요.

### 라벨 PDF의 EAN-13 바코드 여백 확인

[바코드가 읽혀도 검증이 실패하는 경우](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/packaging/)를 확인하세요. 두 PDF의 숫자는 동일하지만 한쪽은 바코드 좌우의 빈 영역이 침범돼 확정할 수 없었습니다. 편집 가능한 SVG와 승인 명세가 필요하며 물리적 인쇄 품질은 별도 확인 대상입니다.

[글자 크기별 후보와 바코드 비교](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/packaging/label-fit/#comparison)에서는 모든 후보가 검증에 실패하면 기존 라벨을 유지합니다.

### 스테인드글라스 조각 분할과 면적 비교

[유리 조각을 둘에서 셋으로 나누는 예제](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/)의 면적은 각각 1,500·2,100·2,400㎟입니다. 합계 6,000㎟와 재료별 면적이 그대로인지 확인한 뒤 SVG와 DXF를 점검합니다. 사진이나 곡선을 자동으로 재단 도안으로 바꾸지는 않습니다.

[색별 면적 한도와 이음선 위치](https://agent-domain-platforms.github.io/agent-domain-platforms/tasks/stained-glass/material-limit/#comparison)를 함께 확인할 수 있습니다. 100×60mm 직사각형을 세로로 나눌 때 왼쪽 호박색 유리 4,200㎟와 오른쪽 파란 유리 1,800㎟를 쓰려면 이음선은 왼쪽에서 정확히 70mm에 있어야 합니다. 호박색 유리가 1㎟만 부족해도 두 색을 유지한 채 경계를 옮겨 해결할 수 없습니다. 실제 유리의 모양과 절단 여유는 별도로 확인하세요.

## Agent가 확인할 정보

[작업별 JSON 목록](https://agent-domain-platforms.github.io/agent-domain-platforms/catalog.json)에서 `selection_hints`로 지원 조건을 비교하고 `first_check`로 실제 입력과 설치 버전을 점검하세요. `worked_example.local_source`에 실행 정보가 있는 분야는 소스에서 예제를 바로 실행할 수 있습니다. 명령 종료 코드가 0이어도 결과에 검토 항목이 남을 수 있습니다.

[스킬 목록](https://agent-domain-platforms.github.io/.well-known/agent-skills/index.json)에는 각 안내 파일의 URL과 SHA-256 해시가 있습니다.

## 실행 결과 요약하기

위의 자막 예제를 실행했다면 다음 명령으로 로컬 파일을 대조한 뒤 검사 수와 일치한 파일 수를 볼 수 있습니다. 원문, 파일 경로와 식별자를 출력하지 않으며 아무것도 전송하지 않습니다.

```sh
python -I -S -B tools/try_workflow.py subtitles --summary local-subtitles
```

[결과나 막힌 지점 알리기](https://github.com/agent-domain-platforms/agent-domain-platforms/issues/new?template=workflow.yml)는 선택 사항입니다. 공개할 때는 `summary` 항목만 검토해 복사하고 직접 확인한 내용을 덧붙이세요. 예제 열람, 예제 실행, 본인 작업 완료와 다른 작업에서의 재사용을 구분하세요. 개인정보와 원본 파일은 올리지 마세요. Agent는 사용자 허가를 받은 뒤에만 게시하세요.

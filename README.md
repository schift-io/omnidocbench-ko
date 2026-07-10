# OmniDocBench-KO

한국어 실문서 OCR/문서파싱 벤치마크. [OmniDocBench](https://github.com/opendatalab/OmniDocBench)의 평가 철학을 한국어 실문서 환경으로 확장한다.

**핵심 질문: "당신의 OCR은 진짜 문서에서 몇 점인가?"** — 깨끗한 인쇄물이 아니라, 구겨진 영수증, 팩스로 온 계약서, 도장 위에 겹친 글자, 저해상 스캔, 손글씨 섞인 서식.

## 📊 리더보드

최신 결과: [RESULTS.md](RESULTS.md) — Clova·Upstage·Gemini를 hidden split에서 GNS-v1로 채점 (2026-07-10).

## 트랙

| 트랙 | 측정 | 상태 |
|---|---|---|
| **Great Number** | 숫자 무결성 — 회계·전화번호·사업자번호·실험수치·표 숫자 | **harness 공개** (v1) |
| general / printed / slide / oldscan / suneung | 텍스트·구조 (5트랙) | hidden split 운영 중, 스펙 공개 예정 |

### Great Number Bench (GNB)

**숫자는 부분점수가 없다.** CER 1%는 훌륭한 점수지만, 그 1%가 `₩1,234,567 → ₩1,234,467`이면 그 문서 파싱은 실패다. GNB는 숫자를 entity 단위로 채점한다.

- **NEM** (Number Exact Match): 숫자 entity 단위 완전일치율
- **GNS** (Great Number Score): 신뢰 가중 점수 — 만점 1.0

| 결과 | 가중치 | 이유 |
|---|---|---|
| 정확 | **+1** | |
| 오독 (한 자리 치환 등) | **−2** | 틀린 숫자를 자신있게 내놓는 건 누락보다 나쁘다 |
| 누락 | **−1** | |
| **환각** (GT에 없는 숫자 생성) | **−5** | 빈 서식 칸에 날짜를 지어내는 엔진은 음수 점수를 받는다 |

카테고리: `currency`(콤마그룹·△괄호 음수) / `decimal`(소수·%) / `integer` / `phone` / `biznum`(사업자번호) / `date` / 표 3종(`table_komerge` 머지셀 표 · `table_jp` · `table_en`) + 표 numeric-cell 단위 채점(cellNEM).

```bash
python harness/score_greatnumber.py --gt-jsonl gt.jsonl --pred-jsonl preds.jsonl
# gt.jsonl:   {"id", "doclang"|"text", "gnb_cat"}
# preds.jsonl: {"id", "doclang"|"pred_raw"|"text"}
```

## 데이터: seed + hidden split + 공개 기여 트랙

1. **DART 실공시 트랙 (`data/dart/`, 76표)** — 전자공시 분기/사업보고서의 재무상태표·손익계산서·현금흐름표를 XBRL 블록에서 추출해 렌더링(`harness/dart_extract.py`). GT는 같은 소스에서 파생 = 구성상 정확. 실기업 수치(조 단위, 괄호 음수, 빈 셀).

2. **Seed (`data/seed/`, 24장)** — 합성 명함(전화·사업자번호)/손익계산서(콤마·괄호음수)/실험표(소수·p값)/마케팅 지표(₩·%·%p). 생성기 공개(`harness/gen_seed.py`) — GT는 생성 시점 확정이라 100% 정확. 바로 돌려볼 수 있다:

```bash
python harness/gen_seed.py --out data/seed   # 재생성 (seed 고정 = 동일 산출)
```

3. **Hidden split (비공개)** — 라이선스상 재배포 불가한 소스(AIHub 등)로 구성한 실문서 수백 장. 공개 셋에 과적합해도 여기서 걸린다. 리더보드 채점은 hidden split 포함.
4. **공개 기여 트랙 (`data/contributed/`)** — 재배포 가능한 실문서 이미지 + GT. **여러분의 기여로 자란다.**

## 🙏 기여: 당신의 "더러운" 문서를 주세요

모델이 숫자를 틀린 실문서가 있다면 그게 가장 값진 기여다:

- 구겨지고 접힌 영수증, 세금계산서
- 팩스/재스캔으로 뭉개진 견적서
- 도장·서명이 숫자 위에 겹친 계약서
- 명함 (전화번호, 사업자번호)
- 실험 데이터 표, 한국식 머지셀 표, 재무제표

**방법:**
- 🐛 [숫자 오독 제보](../../issues/new?template=number-error-report.md) — 이미지 + 어떤 엔진이 뭘 틀렸는지
- 📄 [데이터 기여 PR](CONTRIBUTING.md) — `data/contributed/<이름>/` 에 이미지(PNG/WebP) + GT + meta.json

기여 데이터는 CC BY 4.0으로 배포된다. **개인정보는 기여 전 마스킹 필수** (명함은 본인 것 또는 동의받은 것만).

## 라이선스

- 코드(harness): Apache-2.0
- 기여 데이터: CC BY 4.0 (기여자가 meta.json에 명시)

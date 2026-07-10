# GNB 리더보드

**측정: 2026-07-10 · GNB hidden split "core" (146장, 숫자 entity 5,719개) · 단일 런**

> hidden split은 라이선스상 재배포 불가 소스(AIHub 파생)로 구성된 한국 실문서 세트다.
> 데이터는 비공개, 채점기는 이 repo(`harness/score_greatnumber.py`) 그대로다.
> 카테고리 구성: phone 20 · biznum 20 · currency 25 · decimal 25 · integer 25 · 머지셀 표 15 · EN 표 15 · JP 표 1.

| 엔진 (버전) | **GNS** | NEM | 오독 | 누락 | 환각 |
|---|---|---|---|---|---|
| Gemini (`gemini-3.1-flash-lite`) | **+0.450** | 0.886 | 2.7% | 8.8% | 5.8% |
| Clova OCR (NCP General V2) | **+0.379** | **0.905** | 3.5% | 6.0% | 7.6% |
| Upstage (document-parse, standard) | **−0.385** | 0.870 | 3.8% | 9.1% | **19.3%** |

GNS = (정확×1 − 치환×1 − 자릿수/소수점이동×3 − 누락×1 − 환각×5) / GT숫자, 범위 [−1, +1].
"오독"(위 표의 %)은 치환+자릿수변화+소수점이동을 합친 raw 값이나, GNS는 severity로 나눠 가중한다 —
82,000,000→8,200,000(0 하나 빠져 10배 값 오차)과 1,234,567→1,234,467(끝자리 오독) 은 편집거리는
똑같이 1이지만 회계적 위험은 전혀 다르므로 전자를 −3, 후자를 −1로 구분한다. 환각 = GT에 없는 숫자를
생성한 비율(pred 기준).

## 읽는 법 — 이 표가 말하는 것

**NEM(적중률)과 GNS(신뢰)는 다른 질문이다.** Clova는 가장 많이 맞추지만(NEM 0.905) 환각이 발목을 잡고, Upstage는 NEM 0.870으로 준수한데 GNS가 음수다 — 환각 19.3% 때문에.

카테고리로 쪼개면 원인이 보인다 (Upstage):

| 카테고리 | NEM | 환각 |
|---|---|---|
| 한국식 머지셀 표 | **0.981** | 7.3% |
| JP 표 | **1.000** | 2.0% |
| 명함/전화 문서 | 0.580 | **55.4%** |
| 사업자번호 서식 | 0.765 | **48.8%** |

**표 파싱은 최강급인데, 서식·명함류 조밀 문서에서 숫자를 절반 가까이 지어낸다.** 이 패턴(빈 서식 칸에 숫자 창조)은 우리가 테스트한 다른 모델들에서도 동일하게 관찰됐다 — 현세대 문서 파싱 엔진의 공통 급소다. GNB가 존재하는 이유.

## OmniDocBench-KO와의 관계

이 GNB 리더보드는 [OmniDocBench-KO](../models/ocr/bench/RESULTS_5TRACK.md) 5트랙(일반/표금융/필기/슬라이드/수식,
text edit-distance 기반)과 **나란히 서는 독립된 6번째 트랙**이다 — 같은 이미지·같은 GT를 재사용하지 않는다.
5트랙은 "구조/텍스트를 얼마나 정확히 옮기는가", GNB는 "숫자를 얼마나 믿을 수 있는가"를 각각 전담한다.

## 재현·반박

- 가중치에 이견이 있으면 4축 원시값(NEM/오독/누락/환각)으로 자기 가중 재계산이 가능하다.
- 공개 데이터(`data/dart/`, `data/seed/`, `data/contributed/`)로 어떤 엔진이든 직접 채점해볼 수 있다:

```bash
python harness/build_gt_jsonl.py > gt.jsonl
# 엔진 출력 → preds.jsonl ({"id", "pred_raw"})
python harness/score_greatnumber.py --gt-jsonl gt.jsonl --pred-jsonl preds.jsonl --json-out my.json
python harness/leaderboard.py my-engine=my.json
```

- 결과에 이의가 있거나 자기 엔진을 리더보드에 올리고 싶으면 issue로.

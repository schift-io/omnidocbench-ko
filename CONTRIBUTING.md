# 데이터 기여 가이드

## PR 구조

```
data/contributed/<slug>/
  image.png            # 또는 .webp/.jpg — 원본 해상도 유지
  gt.md                # GT 전문 (markdown 또는 plain text — 숫자가 정확하면 충분)
  meta.json
```

`meta.json`:

```json
{
  "source": "직접 촬영한 우리 회사 영수증",
  "license": "CC-BY-4.0",
  "consent": true,
  "pii_masked": true,
  "categories": ["currency", "table_komerge"],
  "difficulty": "구겨짐 + 도장 겹침"
}
```

## 규칙

1. **재배포 가능한 이미지만.** 본인이 권리를 갖거나 CC/공공 라이선스인 것. AIHub 등 재배포 금지 소스 불가.
2. **PII 마스킹 필수.** 타인의 이름/전화번호/주민번호/계좌는 가리고, GT도 마스킹 후 기준으로 작성. 명함은 본인 것 또는 동의받은 것만.
3. **GT의 숫자는 반드시 정확해야 한다.** 벤치의 존재 이유다. 육안 검수 2회 권장.
4. 숫자가 없는 문서는 Great Number 트랙엔 부적합 (일반 트랙 기여는 환영).

## 숫자 오독 제보 (issue)

PR이 부담스러우면 issue로: 이미지 첨부 + "어떤 엔진이 `1,234,567`을 `1,234,467`로 읽음" 한 줄이면 된다. 검증 후 저희가 편입한다.
